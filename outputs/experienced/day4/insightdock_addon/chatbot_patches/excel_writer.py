"""Preview-first, append-only Excel workbook write-back."""

from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import secrets

from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Font as DrawingFont, Paragraph, ParagraphProperties, RegularTextRun
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
import pandas as pd
import sqlglot
from sqlglot import exp

from chatbot.db import DatabaseError, QueryResult
from chatbot.excel_source import ExcelSource, MAX_RESULT_BYTES, MAX_RESULT_ROWS, MAX_WORKBOOK_BYTES
from chatbot.excel_sql_policy import validate_excel_sql
from chatbot.sql_policy import PolicyError
from chatbot.dashboard import (
    DashboardQuery, DashboardSection, dashboard_insights, dashboard_summary_metrics,
)

_INVALID_SHEET_CHARS = re.compile(r"[\\/*?:\[\]]")
_DASHBOARD_IDENTIFIER = re.compile(
    r"(?:^|_)(?:id|phone|year|month|zip|postal|code|key|number|no)(?:$|_)|email|identifier|contact", re.I)
_DASHBOARD_PERIOD = re.compile(r"(?:^|_)(?:year|month|quarter|week|period|date)(?:$|_)", re.I)


def _dashboard_category(columns, chart_columns) -> int | None:
    """The column to group by: a text label, else a time period such as calendar_year."""
    text = next((index for index, name in enumerate(columns)
                 if index not in chart_columns and not _DASHBOARD_IDENTIFIER.search(name)), None)
    if text is not None:
        return text
    return next((index for index, name in enumerate(columns)
                 if index not in chart_columns and _DASHBOARD_PERIOD.search(name)), None)


_DASHBOARD_MEASURE = re.compile(
    r"count|sum|total|avg|average|mean|salary|payroll|amount|sales|revenue|profit|"
    r"rate|percent|pct|margin|quantity|qty|score|rating|balance|hires", re.I)
_MAX_CELL_TEXT = 32767
_MAX_COLUMNS = 200
_DASHBOARD_NAVY = "17324D"
_DASHBOARD_BLUE = "2F75B5"
_DASHBOARD_PALE = "EAF1F8"
_DASHBOARD_LIGHT = "F4F7FA"
_DASHBOARD_MUTED = "5B6573"
_CHART_INDIGO = "4F46E5"
_CHART_TEXT = "334155"
_CHART_GRID = "E5E7EB"
_CHART_HELPER_MEASURES = {"salary_count", "valid_salary_count", "non_null_count"}
_CM_PER_ROW = 0.53  # default 15pt Excel row height


@dataclass(frozen=True)
class ExcelDashboardBlock:
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    chart_columns: tuple[int, ...]


@dataclass(frozen=True)
class ExcelWriteProposal:
    sheet_name: str
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    fingerprint: str
    payload_digest: str
    token: str
    chart_columns: tuple[int, ...] = ()
    dashboard: bool = False
    blocks: tuple[ExcelDashboardBlock, ...] = ()
    analysis_sheet_name: str = ""
    dashboard_title: str = ""
    recommendations: tuple[str, ...] = ()
    cleaning_note: str = ""


@dataclass(frozen=True)
class ExcelWriteResult:
    sheet_name: str
    rows_written: int
    columns_written: int
    charts_written: int = 0


def _cell_value(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PolicyError("The result contains a non-finite value and cannot be written safely.")
        # Excel stores 15 significant digits; write exactly what Excel will keep so saves verify.
        return float(f"{value:.15g}")
    if isinstance(value, Decimal):
        if not value.is_finite() or len(value.as_tuple().digits) > 15:
            raise PolicyError("A result number exceeds Excel’s supported precision.")
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, str) and len(value) <= _MAX_CELL_TEXT:
        return value
    raise PolicyError("The result contains an unsupported or oversized cell value.")


def _payload_digest(columns: tuple[str, ...], rows: tuple[tuple[object, ...], ...]) -> str:
    encoded = json.dumps([columns, rows], ensure_ascii=False, default=str, allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_RESULT_BYTES:
        raise PolicyError("The result exceeds the Excel write-back size limit.")
    return hashlib.sha256(encoded).hexdigest()


def _proposal_digest(proposal: ExcelWriteProposal) -> str:
    if not proposal.blocks:
        return _payload_digest(proposal.columns, proposal.rows)
    columns = ("dashboard_title", "analysis_sheet_name", "recommendations", "cleaning_note", "blocks")
    rows = ((proposal.dashboard_title, proposal.analysis_sheet_name, proposal.recommendations,
             proposal.cleaning_note,
             tuple((block.title, block.columns, block.rows, block.chart_columns) for block in proposal.blocks)),)
    return _payload_digest(columns, rows)


class ExcelWriter:
    def __init__(self, source: ExcelSource):
        self.source = source
        self.pending: ExcelWriteProposal | None = None

    def cancel(self) -> None:
        self.pending = None

    def _next_sheet_name(self, requested_name: str, existing: set[str]) -> str:
        candidate = _INVALID_SHEET_CHARS.sub("_", requested_name).strip(" '")[:31] or "Summary"
        if candidate.casefold() not in existing:
            return candidate
        suffix = 2
        while True:
            ending = f"_{suffix}"
            unique = candidate[:31 - len(ending)] + ending
            if unique.casefold() not in existing:
                return unique
            suffix += 1

    def _sheet_names(self) -> set[str]:
        try:
            workbook = load_workbook(self.source.path, read_only=True, data_only=True)
            try:
                return {name.casefold() for name in workbook.sheetnames}
            finally:
                workbook.close()
        except Exception as exc:
            raise DatabaseError("I can’t access the workbook right now. Close it in Excel and try again.") from exc

    def _check_unlocked(self) -> None:
        lock_marker = self.source.path.with_name("~$" + self.source.path.name)
        if lock_marker.exists():
            raise DatabaseError("I can’t access the workbook right now. Close it in Excel and try again.")

    def _reconcile(self, result: QueryResult, sql: str) -> None:
        try:
            canonical = validate_excel_sql(sql)
            ast = sqlglot.parse_one(canonical, read="duckdb")
        except Exception as exc:
            raise PolicyError("The summary calculation could not be independently verified.") from exc
        if not isinstance(ast, exp.Select):
            raise PolicyError("Only a grouped summary query can be written to a new worksheet.")
        from_clause = ast.args.get("from_")
        if (from_clause is None or not isinstance(from_clause.this, exp.Table)
                or from_clause.this.name.casefold() != "sales_sheet"
                or any(ast.args.get(key) for key in ("joins", "where", "having", "limit", "with", "qualify", "distinct"))):
            raise PolicyError("Write-back requires an unfiltered summary directly over the configured worksheet.")
        expected_columns = [expression.alias_or_name for expression in ast.expressions]
        if ([name.casefold() for name in expected_columns]
                != [name.casefold() for name in result.columns]):
            raise PolicyError("The result columns do not match the reconciled summary query.")
        group_columns = []
        group = ast.args.get("group")
        for expression in group.expressions if group is not None else ():
            if not isinstance(expression, exp.Column):
                raise PolicyError("Summary grouping must use source columns directly.")
            group_columns.append(expression.name)
        selected_groups = [expression.name for expression in ast.expressions if isinstance(expression, exp.Column)]
        if len(group_columns) != len(selected_groups) or {name.casefold() for name in group_columns} != {
                name.casefold() for name in selected_groups}:
            raise PolicyError("Every output grouping column must be present in GROUP BY.")
        aggregates = {}
        for expression in ast.expressions:
            value = expression.this if isinstance(expression, exp.Alias) else expression
            if isinstance(value, exp.Column):
                continue
            if not isinstance(value, (exp.Sum, exp.Count)):
                raise PolicyError("Every output column must be a source grouping column or reconciled SUM/COUNT.")
            if value.args.get("distinct"):
                raise PolicyError("Distinct aggregates are not supported for write-back reconciliation.")
            if isinstance(value, exp.Sum) and not isinstance(value.this, exp.Column):
                raise PolicyError("Only direct source-column SUM values can be reconciled.")
            if isinstance(value, exp.Count) and not (isinstance(value.this, exp.Star) or isinstance(value.this, exp.Column)):
                raise PolicyError("Only direct COUNT(*) or COUNT(column) values can be reconciled.")
            output_name = expression.alias_or_name
            if output_name not in result.columns:
                raise PolicyError("The summary output names do not match the query projection.")
            aggregates[output_name] = value
        if not aggregates:
            raise PolicyError("Write-back requires at least one verifiable SUM or COUNT summary.")

        frame = self.source._frame
        resolved_groups = []
        for name in group_columns:
            actual = next((column for column in frame.columns if column.casefold() == name.casefold()), None)
            if actual is None:
                raise PolicyError("A summary grouping column is not present in the source worksheet.")
            resolved_groups.append(actual)
        resolved_aggregates = {}
        for output_name, expression in aggregates.items():
            if isinstance(expression, exp.Sum):
                source_name = expression.this.name
                actual = next((column for column in frame.columns if column.casefold() == source_name.casefold()), None)
                if actual is None:
                    raise PolicyError("A summary value column is not present in the source worksheet.")
                numeric = pd.to_numeric(frame[actual], errors="coerce")
                if numeric.isna().any() or not numeric.map(math.isfinite).all():
                    raise PolicyError("Source totals contain missing or non-finite values and cannot be reconciled.")
                resolved_aggregates[output_name] = ("sum", actual, numeric)
            else:
                source_name = None if isinstance(expression.this, exp.Star) else expression.this.name
                actual = next((column for column in frame.columns if source_name is not None
                               and column.casefold() == source_name.casefold()), None)
                if source_name is not None and actual is None:
                    raise PolicyError("A COUNT column is not present in the source worksheet.")
                resolved_aggregates[output_name] = ("count", actual, None)

        if resolved_groups:
            grouping = frame[resolved_groups].copy()
            grouping.columns = resolved_groups
            aggregate_columns = {}
            for index, (output_name, (kind, source_name, values)) in enumerate(resolved_aggregates.items()):
                column_name = f"aggregate_{index}"
                if kind == "sum":
                    grouping[column_name] = values
                elif source_name is None:
                    grouping[column_name] = True
                else:
                    grouping[column_name] = frame[source_name].notna()
                aggregate_columns[output_name] = column_name
            grouped = grouping.groupby(resolved_groups, dropna=False, sort=False)
            expected = {}
            for key, source_rows in grouped:
                normalized_key = key if isinstance(key, tuple) else (key,)
                metrics = {}
                for output_name, (kind, source_name, _values) in resolved_aggregates.items():
                    if kind == "count" and source_name is None:
                        metrics[output_name] = len(source_rows)
                    else:
                        metrics[output_name] = source_rows[aggregate_columns[output_name]].sum()
                expected[normalized_key] = metrics
        else:
            expected = {(): {output_name: (values.sum() if kind == "sum" else
                                           len(frame) if source_name is None else frame[source_name].notna().sum())
                             for output_name, (kind, source_name, values) in resolved_aggregates.items()}}

        result_positions = {name: index for index, name in enumerate(result.columns)}
        seen = set()
        for row in result.rows:
            key = tuple(row[result_positions[name]] for name in selected_groups)
            if key in seen or key not in expected:
                raise PolicyError("The summary rows do not reconcile with source groups.")
            seen.add(key)
            for output_name, wanted in expected[key].items():
                actual = row[result_positions[output_name]]
                try:
                    matches = math.isclose(float(actual), float(wanted), rel_tol=1e-10, abs_tol=1e-9)
                except (TypeError, ValueError, OverflowError):
                    matches = False
                if not matches:
                    raise PolicyError("The summary totals or counts do not reconcile with the source worksheet.")
        if seen != set(expected):
            raise PolicyError("The summary omitted one or more source groups and cannot be written safely.")

    def preview(self, result: QueryResult, sql: str, sheet_name: str = "Summary", *,
                expected_fingerprint: str | None = None) -> ExcelWriteProposal:
        self.cancel()
        self.source.discover_schema()
        current_fingerprint = self.source.current_workbook_fingerprint()
        if expected_fingerprint is not None and current_fingerprint != expected_fingerprint:
            raise DatabaseError("The workbook changed after the query result. Run the summary again before previewing a write.")
        if not isinstance(sheet_name, str) or not sheet_name.strip():
            raise PolicyError("Enter a name for the new worksheet.")
        columns = tuple(str(column).strip() for column in result.columns)
        if not columns or len(columns) > _MAX_COLUMNS or any(not column or len(column) > 255 for column in columns):
            raise PolicyError("The result has an invalid worksheet column layout.")
        if len({column.casefold() for column in columns}) != len(columns):
            raise PolicyError("Worksheet output columns must have unique names.")
        if (result.truncated or not result.rows or len(result.rows) > MAX_RESULT_ROWS
            or any(len(row) != len(columns) for row in result.rows)):
            raise PolicyError("The result has an invalid row count or shape for write-back.")
        rows = tuple(tuple(_cell_value(value) for value in row) for row in result.rows)
        if any(all(value is None for value in (row[index] for row in rows)) for index in range(len(columns))):
            raise PolicyError("The result contains a column with no values.")
        self._reconcile(result, sql)
        digest = _payload_digest(columns, rows)
        name = self._next_sheet_name(sheet_name, self._sheet_names())
        proposal = ExcelWriteProposal(name, columns, rows, current_fingerprint,
                                      digest, secrets.token_urlsafe(24))
        self.pending = proposal
        return proposal

    def preview_dashboard(self, result: QueryResult, sheet_name: str = "Dashboard", *,
                          expected_fingerprint: str | None = None) -> ExcelWriteProposal:
        self.cancel()
        self.source.discover_schema()
        current_fingerprint = self.source.current_workbook_fingerprint()
        if expected_fingerprint is not None and current_fingerprint != expected_fingerprint:
            raise DatabaseError("The workbook changed after the dashboard query. Run it again before writing.")
        if not isinstance(sheet_name, str) or not sheet_name.strip():
            raise PolicyError("Enter a name for the new worksheet.")
        columns = tuple(str(column).strip() for column in result.columns)
        if (not columns or len(columns) > _MAX_COLUMNS
                or any(not column or len(column) > 255 for column in columns)
                or len({column.casefold() for column in columns}) != len(columns)):
            raise PolicyError("The dashboard result has an invalid worksheet column layout.")
        if (result.truncated or not result.rows or len(result.rows) > MAX_RESULT_ROWS
                or any(len(row) != len(columns) for row in result.rows)):
            raise PolicyError("The dashboard result is empty, truncated, or too large to write safely.")
        rows = tuple(tuple(self._dashboard_cell(column, value) for column, value in zip(columns, row))
                     for row in result.rows)
        if any(all(row[index] is None for row in rows) for index in range(len(columns))):
            raise PolicyError("The dashboard result contains a column with no values.")
        chart_columns = self._dashboard_chart_columns(columns, rows)
        digest = _payload_digest(columns, rows)
        name = self._next_sheet_name(sheet_name, self._sheet_names())
        proposal = ExcelWriteProposal(name, columns, rows, current_fingerprint,
                                      digest, secrets.token_urlsafe(24), chart_columns, True)
        self.pending = proposal
        return proposal

    def create_dashboard(self, result: QueryResult, sheet_name: str = "Dashboard", *,
                         expected_fingerprint: str | None = None) -> ExcelWriteResult:
        proposal = self.preview_dashboard(result, sheet_name, expected_fingerprint=expected_fingerprint)
        return self.execute(proposal, confirmed=True)

    def create_dashboard_sections(self, sections: tuple[DashboardSection, ...], sheet_name: str = "Dashboard", *,
                                  expected_fingerprint: str, dashboard_title: str = "",
                                  recommendations: tuple[str, ...] = (), cleaning_note: str = "") -> ExcelWriteResult:
        self.cancel()
        if not 1 <= len(sections) <= 6:
            raise PolicyError("An Excel dashboard needs between one and six analysis sections.")
        if (not isinstance(dashboard_title, str) or len(dashboard_title) > 200
                or not isinstance(recommendations, tuple) or len(recommendations) > 20
                or any(not isinstance(item, str) or len(item) > 2000 for item in recommendations)
                or not isinstance(cleaning_note, str) or len(cleaning_note) > 2000):
            raise PolicyError("The dashboard workbook summary is invalid or too large.")
        blocks = []
        for section in sections:
            self.cancel()
            if not section.result.rows:
                raise PolicyError(f"The {section.query.title} analysis is empty. No partial workbook was written.")
            proposal = self.preview_dashboard(section.result, sheet_name,
                                              expected_fingerprint=expected_fingerprint)
            blocks.append(ExcelDashboardBlock(section.query.title, proposal.columns, proposal.rows,
                tuple(column for column in proposal.chart_columns
                      if proposal.columns[column].casefold() not in _CHART_HELPER_MEASURES)))
        if sum(len(block.rows) for block in blocks) > MAX_RESULT_ROWS:
            self.cancel()
            raise PolicyError("The combined dashboard exceeds the worksheet row limit.")
        first = blocks[0]
        # One append-only proposal commits every table/chart in a single verified workbook replacement.
        self.cancel()
        existing_names = self._sheet_names()
        analysis_sheet_name = self._next_sheet_name("Analysis", existing_names | {proposal.sheet_name.casefold()})
        proposal = replace(
            proposal, columns=first.columns, rows=first.rows, blocks=tuple(blocks),
            analysis_sheet_name=analysis_sheet_name,
            dashboard_title=dashboard_title.strip() or "Data Insights Dashboard",
            recommendations=recommendations, cleaning_note=cleaning_note,
        )
        proposal = replace(proposal, payload_digest=_proposal_digest(proposal))
        self.pending = proposal
        return self.execute(proposal, confirmed=True)

    @staticmethod
    def _dashboard_cell(column: str, value: object) -> object:
        if isinstance(value, Decimal) and value.is_finite() and len(value.as_tuple().digits) > 15:
            # Dashboard aggregates (e.g. MySQL AVG) may carry more digits than Excel can store.
            value = float(value)
        if (isinstance(value, str) and _DASHBOARD_MEASURE.search(column)
                and not _DASHBOARD_IDENTIFIER.search(column)):
            try:
                number = Decimal(value)
                converted = float(number)
                if number.is_finite() and math.isfinite(converted):
                    return _cell_value(converted)
            except (InvalidOperation, ValueError, OverflowError):
                pass
        return _cell_value(value)

    @staticmethod
    def _dashboard_chart_columns(columns: tuple[str, ...],
                                 rows: tuple[tuple[object, ...], ...]) -> tuple[int, ...]:
        numeric = tuple(index for index, name in enumerate(columns)
                        if not _DASHBOARD_IDENTIFIER.search(name)
                        and any(isinstance(row[index], (int, float)) and not isinstance(row[index], bool)
                                for row in rows)
                        and all(row[index] is None or isinstance(row[index], (int, float))
                                and not isinstance(row[index], bool)
                                and math.isfinite(float(row[index])) for row in rows))
        category = _dashboard_category(columns, numeric)
        return numeric[:4] if category is not None else ()

    def execute(self, proposal: ExcelWriteProposal, *, confirmed: bool = False) -> ExcelWriteResult:
        if self.pending is not proposal or self.pending.token != proposal.token:
            raise PolicyError("This Excel write preview has expired or already been used.")
        if not confirmed:
            raise PolicyError("Review the preview and explicitly confirm before writing to the workbook.")
        if _proposal_digest(proposal) != proposal.payload_digest:
            self.cancel()
            raise PolicyError("The Excel write preview failed its integrity check.")
        path = self.source.path
        temp_path: Path | None = None
        workbook = None
        try:
            self._check_unlocked()
            if self.source.current_workbook_fingerprint() != proposal.fingerprint:
                raise DatabaseError("The workbook changed after preview. Nothing was written; review a fresh preview.")
            existing_names = self._sheet_names()
            proposal_names = {proposal.sheet_name.casefold()}
            if proposal.blocks:
                if (not proposal.analysis_sheet_name
                        or proposal.analysis_sheet_name.casefold() in proposal_names):
                    raise DatabaseError("The dashboard workbook sheet names did not pass verification.")
                proposal_names.add(proposal.analysis_sheet_name.casefold())
            if proposal_names & existing_names:
                raise DatabaseError("That worksheet name is already in use. Create a fresh preview before writing.")
            original_stat = path.stat()
            workbook = load_workbook(path, data_only=False, keep_links=False)
            if proposal_names & {name.casefold() for name in workbook.sheetnames}:
                raise DatabaseError("That worksheet name is already in use. Create a fresh preview before writing.")
            blocks = proposal.blocks or (ExcelDashboardBlock("", proposal.columns, proposal.rows,
                                                              proposal.chart_columns),)
            if proposal.blocks:
                sheet = workbook.create_sheet(proposal.sheet_name, index=0)
                analysis = workbook.create_sheet(proposal.analysis_sheet_name, index=1)
                workbook.active = workbook.index(sheet)
                charts_written = self._write_dashboard_workbook(workbook, sheet, analysis, proposal)
            else:
                sheet = workbook.create_sheet(proposal.sheet_name)
                for block in blocks:
                    self._write_block(workbook, sheet, block, 1, dashboard=proposal.dashboard)
                if proposal.dashboard:
                    sheet.freeze_panes = "A2"
                charts_written = sum(len(block.chart_columns) for block in blocks)
            with tempfile.NamedTemporaryFile(prefix=".insightdock-", suffix=".xlsx",
                                             dir=path.parent, delete=False) as temp_file:
                temp_path = Path(temp_file.name)
            workbook.save(temp_path)
            workbook.close()
            workbook = None
            os.chmod(temp_path, stat.S_IMODE(original_stat.st_mode))
            if temp_path.stat().st_size > MAX_WORKBOOK_BYTES:
                raise DatabaseError("The updated workbook would exceed the supported size. Nothing was written.")
            self._verify_temp(temp_path, proposal)
            self._check_unlocked()
            if self.source.current_workbook_fingerprint() != proposal.fingerprint:
                raise DatabaseError("The workbook changed after preview. Nothing was written; review a fresh preview.")
            self.source.invalidate()
            os.replace(temp_path, path)
            temp_path = None
            self.cancel()
            return ExcelWriteResult(proposal.sheet_name, sum(len(block.rows) for block in blocks),
                                    max(len(block.columns) for block in blocks), charts_written)
        except DatabaseError:
            self.cancel()
            raise
        except (OSError, PermissionError, ValueError, TypeError) as exc:
            self.cancel()
            raise DatabaseError("I can’t access the workbook right now. Close it in Excel and try again.") from exc
        except Exception as exc:
            self.cancel()
            raise DatabaseError("The workbook write could not be safely verified. Inspect it before retrying.") from exc
        finally:
            if workbook is not None:
                workbook.close()
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _write_block(self, workbook, sheet, block: ExcelDashboardBlock, start: int, *, dashboard: bool) -> None:
        for row_index, row in enumerate((block.columns, *block.rows), start=start):
            for column_index, value in enumerate(row, start=1):
                cell = sheet.cell(row_index, column_index, value)
                if isinstance(value, str):
                    cell.data_type = "s"
        if not dashboard:
            return
        table_ref = f"A{start}:{get_column_letter(len(block.columns))}{start + len(block.rows)}"
        table = Table(displayName=self._table_name(workbook), ref=table_ref)
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showFirstColumn=False,
            showLastColumn=False, showRowStripes=True, showColumnStripes=False)
        sheet.add_table(table)
        category = _dashboard_category(block.columns, block.chart_columns)
        if category is None:
            return
        for chart_index, value_column in enumerate(block.chart_columns):
            chart = BarChart()
            chart.type = "bar"
            chart.style = 10
            chart.title = block.columns[value_column]
            chart.y_axis.title = block.columns[category]
            chart.x_axis.title = block.columns[value_column]
            chart.height = 7
            chart.width = 13
            chart.add_data(Reference(sheet, min_col=value_column + 1,
                min_row=start, max_row=start + len(block.rows)), titles_from_data=True)
            chart.set_categories(Reference(sheet, min_col=category + 1,
                min_row=start + 1, max_row=start + len(block.rows)))
            sheet.add_chart(chart, f"A{start + len(block.rows) + 3 + chart_index * 16}")

    def _write_dashboard_workbook(self, workbook, sheet, analysis, proposal: ExcelWriteProposal) -> int:
        blocks = proposal.blocks
        summary_sections = []
        for index, block in enumerate(blocks):
            category = _dashboard_category(block.columns, block.chart_columns)
            query = DashboardQuery(
                f"section_{index}", block.title, "excel", "", "",
                block.columns[category] if category is not None else "",
                tuple(block.columns[column] for column in block.chart_columns),
            )
            kept = [column for column, name in enumerate(block.columns)
                    if name.casefold() not in _CHART_HELPER_MEASURES]
            result = QueryResult([block.columns[column] for column in kept],
                                 [[row[column] for column in kept] for row in block.rows], 0, False, 0.0)
            summary_sections.append(DashboardSection(query, result))

        self._write_analysis_sheet(workbook, analysis, blocks, proposal.cleaning_note)
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 85
        sheet.sheet_properties.tabColor = _DASHBOARD_NAVY
        for column in range(1, 15):
            sheet.column_dimensions[get_column_letter(column)].width = 14
        sheet.merge_cells("A1:N1")
        self._styled_text(sheet["A1"], proposal.dashboard_title, Font(name="Aptos Display", size=22,
            bold=True, color="FFFFFF"), _DASHBOARD_NAVY, Alignment(vertical="center"))
        sheet.row_dimensions[1].height = 38
        sheet.merge_cells("A2:N2")
        self._styled_text(
            sheet["A2"],
            f"{len(blocks)} analysis sections  |  Generated {datetime.now().astimezone():%d %b %Y, %H:%M %Z}",
            Font(name="Aptos", size=10, italic=True, color=_DASHBOARD_MUTED),
            _DASHBOARD_LIGHT, Alignment(vertical="center"),
        )
        sheet.row_dimensions[2].height = 24
        sheet.merge_cells("A3:N3")
        self._styled_text(sheet["A3"], f"Detailed result tables are on the {proposal.analysis_sheet_name} sheet.",
                          Font(name="Aptos", size=9, color=_DASHBOARD_BLUE, underline="single"),
                          "FFFFFF", Alignment(vertical="center"))
        sheet["A3"].hyperlink = f"#'{proposal.analysis_sheet_name.replace(chr(39), chr(39) * 2)}'!A1"
        sheet.row_dimensions[3].height = 22

        row = 5
        self._dashboard_heading(sheet, row, "KEY PERFORMANCE INDICATORS")
        row += 1
        metrics = dashboard_summary_metrics(tuple(summary_sections))[:4]
        if metrics:
            widths = [4, 4, 3, 3]
            cursor = 1
            for index, (label, value, group) in enumerate(metrics):
                end = cursor + widths[index] - 1
                fill = _DASHBOARD_PALE if index % 2 == 0 else _DASHBOARD_LIGHT
                for card_row in range(row, row + 3):
                    for column in range(cursor, end + 1):
                        cell = sheet.cell(card_row, column)
                        cell.fill = PatternFill("solid", fgColor=fill)
                        cell.border = Border(
                            top=Side(style="thin", color="D6E0EA") if card_row == row else Side(),
                            bottom=Side(style="thin", color="D6E0EA") if card_row == row + 2 else Side(),
                            left=Side(style="thin", color="D6E0EA") if column == cursor else Side(),
                            right=Side(style="thin", color="D6E0EA") if column == end else Side(),
                        )
                self._styled_text(sheet.cell(row, cursor), label.upper(),
                                  Font(name="Aptos", size=9, bold=True, color=_DASHBOARD_MUTED),
                                  fill, Alignment(vertical="center"))
                self._styled_text(sheet.cell(row + 1, cursor), value,
                                  Font(name="Aptos Display", size=18, bold=True, color=_DASHBOARD_NAVY),
                                  fill, Alignment(vertical="center"))
                self._styled_text(sheet.cell(row + 2, cursor), group or "Across returned results",
                                  Font(name="Aptos", size=9, color=_DASHBOARD_MUTED),
                                  fill, Alignment(vertical="center", wrap_text=True))
                cursor = end + 1
            for card_row, height in ((row, 21), (row + 1, 34), (row + 2, 25)):
                sheet.row_dimensions[card_row].height = height
        else:
            self._write_dashboard_note(sheet, row, "No summary metrics were available for these analyses.")
            sheet.row_dimensions[row].height = 24
        row += 4

        insights = [insight for section in summary_sections for insight in dashboard_insights(section.result)[:2]][:12]
        self._dashboard_heading(sheet, row, "KEY INSIGHTS")
        row += 1
        for insight in insights or ("No ranked findings were available for these analyses.",):
            self._write_dashboard_note(sheet, row, f"•  {insight}")
            sheet.row_dimensions[row].height = 28
            row += 1

        self._dashboard_heading(sheet, row, "RECOMMENDED ACTIONS")
        row += 1
        for recommendation in proposal.recommendations or ("No recommendations were requested.",):
            self._write_dashboard_note(sheet, row, f"•  {recommendation}")
            sheet.row_dimensions[row].height = 34
            row += 1

        self._dashboard_heading(sheet, row, "DATA PREPARATION")
        row += 1
        self._write_dashboard_note(
            sheet, row, proposal.cleaning_note or
            "Source data was not modified. See the analysis tables for the exact returned values.")
        sheet.row_dimensions[row].height = 32
        row += 2
        self._dashboard_heading(sheet, row, "VISUAL ANALYSIS")
        chart_start = row + 1

        chart_count = 0
        row = chart_start + 1
        for block_index, block in enumerate(blocks):
            if not block.chart_columns:
                continue
            category = _dashboard_category(block.columns, block.chart_columns)
            if category is None:
                continue
            data_start, data_end = self._analysis_data_rows(blocks, block_index)
            self._chart_section_heading(sheet, row, block.title)
            row += 2
            labels = [str(item[category]) for item in block.rows]
            horizontal = len(labels) > 8 or max((len(label) for label in labels), default=0) > 14
            single = len(block.chart_columns) == 1
            width = 37.0 if single else 18.3
            height = (max(7.5, min(16.0, 2.8 + 0.62 * len(labels))) if horizontal
                      else (8.5 if single else 7.5))
            rows_needed = math.ceil(height / _CM_PER_ROW) + 2
            for position, value_column in enumerate(block.chart_columns):
                chart = self._styled_bar_chart(
                    title=self._chart_label(block.columns[value_column]), horizontal=horizontal,
                    width=width, height=height, labels=len(labels) <= 25)
                chart.add_data(Reference(analysis, min_col=value_column + 1,
                    min_row=data_start - 1, max_row=data_end), titles_from_data=True)
                chart.set_categories(Reference(analysis, min_col=category + 1,
                    min_row=data_start, max_row=data_end))
                self._style_series(chart)
                anchor_column = 1 if position % 2 == 0 else 8
                if position and position % 2 == 0:
                    row += rows_needed
                sheet.add_chart(chart, f"{get_column_letter(anchor_column)}{row}")
                chart_count += 1
            row += rows_needed + 1
        if not chart_count:
            self._write_dashboard_note(sheet, chart_start, "No chartable measures were returned.")
            last_row = chart_start
        else:
            last_row = row
        sheet.freeze_panes = "A4"
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.page_margins.left = 0.25
        sheet.page_margins.right = 0.25
        sheet.print_area = f"A1:N{last_row}"
        workbook.active = workbook.index(sheet)
        return chart_count

    def _write_analysis_sheet(self, workbook, sheet, blocks: tuple[ExcelDashboardBlock, ...],
                              cleaning_note: str) -> None:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 90
        sheet.sheet_properties.tabColor = _DASHBOARD_BLUE
        max_columns = max(len(block.columns) for block in blocks)
        last_column = get_column_letter(max_columns)
        sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_columns)
        self._styled_text(sheet.cell(1, 1), "Analysis Details",
                          Font(name="Aptos Display", size=18, bold=True, color="FFFFFF"),
                          _DASHBOARD_NAVY, Alignment(vertical="center"))
        sheet.row_dimensions[1].height = 34
        sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_columns)
        self._styled_text(sheet.cell(2, 1), cleaning_note or
                          "These tables contain the exact aggregate values used by the dashboard.",
                          Font(name="Aptos", size=9, italic=True, color=_DASHBOARD_MUTED),
                          _DASHBOARD_LIGHT, Alignment(vertical="center", wrap_text=True))
        sheet.row_dimensions[2].height = 30

        start = 4
        for block in blocks:
            sheet.merge_cells(start_row=start, start_column=1, end_row=start, end_column=max_columns)
            self._styled_text(sheet.cell(start, 1), block.title,
                              Font(name="Aptos", size=11, bold=True, color="FFFFFF"),
                              _DASHBOARD_BLUE, Alignment(vertical="center"))
            sheet.row_dimensions[start].height = 25
            header_row = start + 1
            self._write_block(workbook, sheet, block, header_row, dashboard=False)
            for column, name in enumerate(block.columns, start=1):
                cell = sheet.cell(header_row, column)
                cell.font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor=_DASHBOARD_NAVY)
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                cell.border = Border(bottom=Side(style="thin", color="FFFFFF"))
                values = [str(name), *(str(row[column - 1]) for row in block.rows)]
                sheet.column_dimensions[get_column_letter(column)].width = min(
                    42, max(13, max(len(value) for value in values) + 2))
                for row_index in range(header_row + 1, header_row + len(block.rows) + 1):
                    data_cell = sheet.cell(row_index, column)
                    data_cell.alignment = Alignment(
                        horizontal="right" if isinstance(data_cell.value, (int, float)) else "left",
                        vertical="center")
                    if isinstance(data_cell.value, (int, float)) and not isinstance(data_cell.value, bool):
                        data_cell.number_format = "#,##0.##;[Red](#,##0.##);-"
            end_row = header_row + len(block.rows)
            table = Table(displayName=self._table_name(workbook),
                          ref=f"A{header_row}:{get_column_letter(len(block.columns))}{end_row}")
            table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showFirstColumn=False,
                showLastColumn=False, showRowStripes=True, showColumnStripes=False)
            sheet.add_table(table)
            start = end_row + 3
        sheet.freeze_panes = "A5"
        sheet.auto_filter.ref = None
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.print_title_rows = "1:2"
        sheet.print_area = f"A1:{last_column}{start - 1}"

    @staticmethod
    def _analysis_data_rows(blocks: tuple[ExcelDashboardBlock, ...], index: int) -> tuple[int, int]:
        start = 4
        for block_index, block in enumerate(blocks):
            header_row = start + 1
            data_start = header_row + 1
            data_end = header_row + len(block.rows)
            if block_index == index:
                return data_start, data_end
            start = data_end + 3
        raise PolicyError("The dashboard analysis block was not found.")

    @staticmethod
    def _styled_text(cell, value: str, font: Font, fill: str,
                     alignment: Alignment) -> None:
        cell.value = value
        cell.data_type = "s"
        cell.font = font
        cell.fill = PatternFill("solid", fgColor=fill)
        cell.alignment = alignment

    @staticmethod
    def _dashboard_heading(sheet, row: int, value: str) -> None:
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
        for column in range(1, 15):
            sheet.cell(row, column).fill = PatternFill("solid", fgColor=_DASHBOARD_NAVY)
        cell = sheet.cell(row, 1)
        cell.value = value
        cell.data_type = "s"
        cell.font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(vertical="center")
        sheet.row_dimensions[row].height = 24

    @staticmethod
    def _write_dashboard_note(sheet, row: int, value: str) -> None:
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
        for column in range(1, 15):
            sheet.cell(row, column).fill = PatternFill("solid", fgColor=_DASHBOARD_LIGHT)
        cell = sheet.cell(row, 1)
        cell.value = value
        cell.data_type = "s"
        cell.font = Font(name="Aptos", size=10, color=_DASHBOARD_MUTED)
        cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)

    @staticmethod
    def _chart_section_heading(sheet, row: int, title: str) -> None:
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
        cell = sheet.cell(row, 1)
        cell.value = title
        cell.data_type = "s"
        cell.font = Font(name="Aptos Display", size=13, bold=True, color=_DASHBOARD_NAVY)
        cell.alignment = Alignment(vertical="bottom")
        for column in range(1, 15):
            sheet.cell(row, column).border = Border(bottom=Side(style="thin", color="D6E0EA"))
        sheet.row_dimensions[row].height = 26

    @staticmethod
    def _chart_label(column: str) -> str:
        words = re.sub(r"[_\s]+", " ", column).strip()
        words = re.sub(r"\bavg\b", "average", words, flags=re.I)
        words = re.sub(r"\bmax\b", "maximum", words, flags=re.I)
        words = re.sub(r"\bmin\b", "minimum", words, flags=re.I)
        return words[:1].upper() + words[1:]

    @staticmethod
    def _text_properties(size: int, color: str, bold: bool = False) -> RichText:
        props = CharacterProperties(sz=size * 100, b=bold, solidFill=color,
                                    latin=DrawingFont(typeface="Aptos"))
        return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=props), endParaRPr=props)])

    @classmethod
    def _styled_bar_chart(cls, *, title: str, horizontal: bool, width: float, height: float,
                          labels: bool) -> BarChart:
        chart = BarChart()
        chart.type = "bar" if horizontal else "col"
        chart.grouping = "clustered"
        chart.varyColors = False
        chart.legend = None
        chart.width = width
        chart.height = height
        chart.gapWidth = 45 if horizontal else 70
        chart.roundedCorners = False

        title_props = CharacterProperties(sz=1200, b=True, solidFill=_DASHBOARD_NAVY,
                                          latin=DrawingFont(typeface="Aptos"))
        chart.title = Title(tx=Text(rich=RichText(p=[Paragraph(
            pPr=ParagraphProperties(defRPr=title_props),
            r=[RegularTextRun(rPr=title_props, t=title[:80])])])), overlay=False)

        category_axis, value_axis = chart.x_axis, chart.y_axis
        for axis in (category_axis, value_axis):
            axis.delete = False
            axis.title = None
            axis.txPr = cls._text_properties(9, _CHART_TEXT)
        category_axis.majorGridlines = None
        category_axis.majorTickMark = "none"
        category_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=_CHART_GRID))
        value_axis.numFmt = "#,##0"
        value_axis.majorTickMark = "none"
        value_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
        value_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill=_CHART_GRID))
        if horizontal:
            # Keep the analysis-table order top-to-bottom, with values along the bottom.
            category_axis.scaling.orientation = "maxMin"
            value_axis.crosses = "max"

        if labels:
            chart.dLbls = DataLabelList()
            chart.dLbls.showVal = True
            for flag in ("showSerName", "showCatName", "showLegendKey", "showPercent", "showBubbleSize"):
                setattr(chart.dLbls, flag, False)
            chart.dLbls.numFmt = "#,##0"
            chart.dLbls.position = "outEnd"
            chart.dLbls.txPr = cls._text_properties(9, _CHART_TEXT)
        chart.graphical_properties = GraphicalProperties(noFill=False, solidFill="FFFFFF",
                                                         ln=LineProperties(solidFill="D6E0EA"))
        return chart

    @staticmethod
    def _style_series(chart: BarChart) -> None:
        for series in chart.series:
            series.graphicalProperties = GraphicalProperties(solidFill=_CHART_INDIGO,
                                                             ln=LineProperties(noFill=True))
            series.invertIfNegative = False

    def _table_name(self, workbook) -> str:
        existing = {table.displayName.casefold() for sheet in workbook.worksheets
                    for table in sheet.tables.values()}
        base, index = "DashboardData", 2
        name = base
        while name.casefold() in existing:
            name = f"{base}{index}"
            index += 1
        return name

    @staticmethod
    def _verify_temp(path: Path, proposal: ExcelWriteProposal) -> None:
        workbook = load_workbook(path, read_only=not proposal.dashboard, data_only=False)
        try:
            if proposal.sheet_name not in workbook.sheetnames:
                raise DatabaseError("The saved worksheet did not pass verification.")
            sheet = workbook[proposal.sheet_name]
            if proposal.blocks:
                if proposal.analysis_sheet_name not in workbook.sheetnames:
                    raise DatabaseError("The saved analysis worksheet did not pass verification.")
                analysis = workbook[proposal.analysis_sheet_name]
                if (sheet.cell(1, 1).value != proposal.dashboard_title
                        or sheet.sheet_view.showGridLines
                        or workbook.index(sheet) != 0 or workbook.active != sheet
                        or analysis.cell(1, 1).value != "Analysis Details"
                        or sheet.tables or len(sheet._charts) !=
                        sum(len(block.chart_columns) for block in proposal.blocks)):
                    raise DatabaseError("The formatted dashboard sheet did not pass verification.")
                start = 4
                expected_refs = []
                for block in proposal.blocks:
                    if (analysis.cell(start, 1).value != block.title
                            or analysis.cell(start, 1).data_type == "f"):
                        raise DatabaseError("The saved dashboard section title did not pass verification.")
                    start += 1
                    for row_index, expected_row in enumerate((block.columns, *block.rows), start=start):
                        cells = tuple(analysis.iter_rows(min_row=row_index, max_row=row_index,
                                                      max_col=len(block.columns)))[0]
                        if tuple(cell.value for cell in cells) != expected_row or any(cell.data_type == "f" for cell in cells):
                            raise DatabaseError("The saved dashboard section did not match its analysis.")
                    expected_refs.append(f"A{start}:{get_column_letter(len(block.columns))}{start + len(block.rows)}")
                    start += len(block.rows) + 3
                if sorted(table.ref for table in analysis.tables.values()) != sorted(expected_refs):
                    raise DatabaseError("The saved dashboard tables or charts did not pass verification.")
                expected_charts = sum(len(block.chart_columns) for block in proposal.blocks)
                if any(proposal.analysis_sheet_name.casefold() not in
                       series.val.numRef.f.casefold() for chart in sheet._charts for series in chart.series):
                    raise DatabaseError("The saved dashboard charts do not reference the analysis tables.")
                dashboard_text = "\n".join(
                    str(cell.value) for row in sheet.iter_rows() for cell in row if cell.value is not None)
                if (any(recommendation not in dashboard_text for recommendation in proposal.recommendations)
                        or (proposal.cleaning_note and proposal.cleaning_note not in dashboard_text)
                        or len(sheet._charts) != expected_charts):
                    raise DatabaseError("The saved dashboard summary did not pass verification.")
                return
            expected = (proposal.columns, *proposal.rows)
            for row_index, expected_row in enumerate(expected, start=1):
                actual = next(sheet.iter_rows(min_row=row_index, max_row=row_index, values_only=True))
                actual = tuple(actual[:len(expected_row)])
                if actual != tuple(expected_row):
                    raise DatabaseError("The saved worksheet did not match the approved preview.")
                for cell in sheet[row_index][:len(expected_row)]:
                    if cell.data_type == "f":
                        raise DatabaseError("The saved worksheet contains an unexpected formula.")
            if sheet.max_row != len(expected) or sheet.max_column != len(proposal.columns):
                raise DatabaseError("The saved worksheet dimensions did not match the approved preview.")
            if proposal.dashboard:
                expected_ref = f"A1:{get_column_letter(len(proposal.columns))}{len(expected)}"
                if (len(sheet.tables) != 1 or next(iter(sheet.tables.values())).ref != expected_ref
                        or len(sheet._charts) != len(proposal.chart_columns)):
                    raise DatabaseError("The saved dashboard table or charts did not pass verification.")
        finally:
            workbook.close()

def dashboard_workbook_bytes(sections: tuple[DashboardSection, ...], title: str, *,
                             recommendations: tuple[str, ...] = (), cleaning_note: str = "") -> bytes:
    """Build a standalone Dashboard + Analysis workbook in memory for download or email.

    Uses the same layout and native charts as workbook write-back; no file or source is touched.
    """
    from io import BytesIO
    from openpyxl import Workbook

    sections = tuple(section for section in sections if section.result.rows)
    if not 1 <= len(sections) <= 6:
        raise PolicyError("An Excel dashboard needs between one and six non-empty analysis sections.")
    blocks = []
    for section in sections:
        columns = tuple(str(column).strip() for column in section.result.columns)
        rows = tuple(tuple(ExcelWriter._dashboard_cell(column, value) for column, value in zip(columns, row))
                     for row in section.result.rows)
        chart_columns = ExcelWriter._dashboard_chart_columns(columns, rows)
        blocks.append(ExcelDashboardBlock(section.query.title, columns, rows, tuple(
            column for column in chart_columns if columns[column].casefold() not in _CHART_HELPER_MEASURES)))
    if sum(len(block.rows) for block in blocks) > MAX_RESULT_ROWS:
        raise PolicyError("The dashboard exceeds the workbook row limit.")
    proposal = ExcelWriteProposal(
        "Dashboard", blocks[0].columns, blocks[0].rows, "", "", "", dashboard=True, blocks=tuple(blocks),
        analysis_sheet_name="Analysis", dashboard_title=(title or "").strip()[:200] or "Data Insights Dashboard",
        recommendations=tuple(recommendations)[:20], cleaning_note=(cleaning_note or "")[:2000])
    workbook = Workbook()
    workbook.remove(workbook.active)
    sheet = workbook.create_sheet("Dashboard")
    analysis = workbook.create_sheet("Analysis")
    # The sheet builders only format the given workbook; they never read the writer's source.
    ExcelWriter(None)._write_dashboard_workbook(workbook, sheet, analysis, proposal)  # type: ignore[arg-type]
    buffer = BytesIO()
    workbook.save(buffer)
    data = buffer.getvalue()
    if len(data) > MAX_WORKBOOK_BYTES:
        raise PolicyError("The dashboard workbook is too large to export.")
    return data
