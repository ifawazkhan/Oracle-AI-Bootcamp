"""Local helpers for explicit dashboard requests and verified result summaries."""

import re
from dataclasses import dataclass, replace
from decimal import Decimal

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from chatbot.db import QueryResult, Schema
from chatbot.report_presentation import display_number, human_label
from chatbot.visualization import Visualization, choose_visualization
from chatbot.sql_policy import PolicyError
from chatbot.reports import decimal_value

_DASHBOARD_CREATION_REQUEST = re.compile(
    r"\b(?:create|build|make|generate)\b(?:\s+\w+){0,4}\s+\bdashboard\b", re.I)
_IDENTIFIER = re.compile(
    r"(?:^|_)(?:id|phone|year|month|zip|postal|code|key|number|no)(?:$|_)|email|identifier|contact", re.I)
_SECTION_TAGS = {"category_type", "section", "section_type", "analysis_type", "result_type"}
_PLACEHOLDER_LABEL = re.compile(
    r"^(?:missing(?:\s+[\w-]+)*|blank|empty|n/?a|null|none|nan|nat|unknown|undefined|"
    r"not\s+(?:available|applicable|specified|provided|recorded)|-+|\?+)$", re.I)


@dataclass(frozen=True)
class DashboardQuery:
    id: str
    title: str
    source: str
    mysql_sql: str
    excel_sql: str
    dimension: str
    measures: tuple[str, ...]


@dataclass(frozen=True)
class DashboardPlan:
    title: str
    queries: tuple[DashboardQuery, ...]


@dataclass(frozen=True)
class DashboardSection:
    query: DashboardQuery
    result: QueryResult


def clean_dashboard_query(query: DashboardQuery, schema: Schema | None = None,
                          excel_schema: Schema | None = None) -> tuple[DashboardQuery, bool]:
    """Trim direct text group labels; blanks become NULL and are excluded by section_result."""
    if not query.dimension:
        return query, False
    if query.source == "mysql":
        field, dialect, cast_type = "mysql_sql", "mysql", "CHAR"
        schemas = (schema,)
    elif query.source == "excel":
        field, dialect, cast_type = "excel_sql", "duckdb", "VARCHAR"
        schemas = (excel_schema or schema,)
    else:
        field, dialect, cast_type = "excel_sql", "duckdb", "VARCHAR"
        schemas = (schema, excel_schema)
    sql = getattr(query, field)
    if not sql:
        return query, False
    try:
        ast = sqlglot.parse_one(sql, read=dialect)
    except SqlglotError:
        return query, False
    if not isinstance(ast, exp.Select):
        return query, False
    projection_index = next((index for index, item in enumerate(ast.expressions)
                             if (item.alias or item.output_name).casefold() == query.dimension.casefold()), None)
    if projection_index is None:
        return query, False
    projection = ast.expressions[projection_index]
    value = projection.this if isinstance(projection, exp.Alias) else projection
    if value.find(exp.Trim) is not None and value.find(exp.Nullif) is not None:
        return query, True
    if not isinstance(value, exp.Column) or value.name.casefold() != query.dimension.casefold():
        return query, False
    column_types = []
    for candidate in schemas:
        if candidate is None:
            continue
        columns = list(candidate.columns)
        for table in candidate.tables or ():
            columns.extend(table.get("columns", ()))
        column_types.extend(
            str(column["type"]) for column in columns
            if column.get("name", "").casefold() == value.name.casefold())
    if not column_types or not all(re.search(
            r"\b(?:NCHAR|NVARCHAR|CHAR|VARCHAR|TINYTEXT|TEXT|MEDIUMTEXT|LONGTEXT|STRING|STR|OBJECT|ENUM|SET|CLOB)\b",
            column_type, re.I) for column_type in column_types):
        return query, False

    normalized = sqlglot.parse_one(
        f"NULLIF(TRIM(CAST({value.sql(dialect=dialect)} AS {cast_type})), '')",
        read=dialect,
    )
    if isinstance(projection, exp.Alias):
        projection.set("this", normalized)
    else:
        ast.expressions[projection_index] = exp.alias_(normalized, query.dimension, quoted=False)
    group = ast.args.get("group")
    if group is not None:
        for item in group.expressions:
            if isinstance(item, exp.Column) and item.name.casefold() == value.name.casefold():
                item.replace(normalized.copy())
    return replace(query, **{field: ast.sql(dialect=dialect)}), True


def clean_section_title(title: str) -> str:
    """Drop placeholder bands such as 'Missing' from analysis titles; those rows are excluded."""
    placeholder = r"(?:missing(?:\s+\w+)?|blank|unknown|n/?a|null|none)"
    cleaned = re.sub(rf"(?<=[(:,;])\s*{placeholder}\s*(?:[,;]\s*|(?=\)))", " ", title, flags=re.I)
    cleaned = re.sub(rf"[,;]\s*{placeholder}\s*(?=\))", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\(\s*(?:bands?\s*:)?\s*\)", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\(\s+", "(", re.sub(r":\s+", ": ", cleaned))
    return " ".join(cleaned.split()) or title


def group_by_safe_query(query: DashboardQuery) -> DashboardQuery:
    """Make grouped dashboard SQL valid under ONLY_FULL_GROUP_BY without changing its groups.

    Ungrouped ORDER BY terms and extra non-aggregate projections are wrapped in MIN(), which is
    deterministic and keeps the ordering of each group (e.g. ORDER BY MIN(salary) for salary bands).
    """
    fields = [("mysql_sql", "mysql")] if query.source != "excel" else []
    fields.append(("excel_sql", "duckdb"))
    changes = {}
    for field, dialect in fields:
        sql = getattr(query, field)
        if not sql:
            continue
        try:
            ast = sqlglot.parse_one(sql, read=dialect)
        except SqlglotError:
            continue
        if not isinstance(ast, exp.Select) or ast.args.get("group") is None:
            continue
        if _make_group_by_safe(ast, query):
            changes[field] = ast.sql(dialect=dialect)
    return replace(query, **changes) if changes else query


def _make_group_by_safe(ast: exp.Select, query: DashboardQuery) -> bool:
    projections = list(ast.expressions)
    aliases = {(item.alias or item.output_name).casefold(): item for item in projections
               if isinstance(item, exp.Alias) or isinstance(item, exp.Column)}
    group_keys: set[str] = set()
    for item in ast.args["group"].expressions:
        if isinstance(item, exp.Literal) and item.is_int:
            index = int(item.this) - 1
            if 0 <= index < len(projections):
                target = projections[index]
                group_keys.add(_key(target.this if isinstance(target, exp.Alias) else target))
            continue
        group_keys.add(_key(item))
        if isinstance(item, exp.Column) and not item.table:
            target = aliases.get(item.name.casefold())
            if target is not None:
                group_keys.add(_key(target.this if isinstance(target, exp.Alias) else target))
                group_keys.add(item.name.casefold())

    def ungrouped(node: exp.Expression) -> bool:
        if _key(node) in group_keys:
            return False
        for column in node.find_all(exp.Column):
            if column.find_ancestor(exp.AggFunc) is not None:
                continue
            if _key(column) in group_keys or (not column.table and column.name.casefold() in group_keys):
                continue
            ancestor = column.parent
            while ancestor is not None and ancestor is not node:
                if _key(ancestor) in group_keys:
                    break
                ancestor = ancestor.parent
            else:
                return True
        return False

    changed = False
    declared = {query.dimension.casefold(), *(measure.casefold() for measure in query.measures)}
    for index, item in enumerate(projections):
        name = (item.alias or item.output_name).casefold()
        value = item.this if isinstance(item, exp.Alias) else item
        if name == query.dimension.casefold() or isinstance(value, exp.Star):
            continue
        if name not in declared and ungrouped(value):
            ast.expressions[index] = exp.alias_(exp.Min(this=value.copy()), item.alias or item.output_name)
            changed = True
    order = ast.args.get("order")
    if order is not None:
        for ordered in order.expressions:
            term = ordered.this
            if isinstance(term, exp.Literal) and term.is_int:
                continue
            if isinstance(term, exp.Column) and not term.table and term.name.casefold() in aliases:
                continue
            if ungrouped(term):
                ordered.set("this", exp.Min(this=term.copy()))
                changed = True
    return changed


def _key(node: exp.Expression) -> str:
    return node.sql(dialect="mysql").casefold()


def dashboard_narrative(sections: tuple[DashboardSection, ...], question: str) -> str:
    text = "\n\n".join(f"{section.query.title}\n{dashboard_explanation(section.result)}" for section in sections)
    recommendations = dashboard_recommendations(question)
    if recommendations:
        text += "\n\nRecommended actions and evidence limits\n" + "\n\n".join(recommendations)
    return text


def dashboard_summary_metrics(sections: tuple[DashboardSection, ...]) -> list[tuple[str, str, str]]:
    metrics = []
    for section in sections:
        if re.search(r"distribution|bands?|buckets?", section.query.title + " " + section.query.dimension, re.I):
            continue
        result = section.result
        for measure in section.query.measures:
            if measure in {"salary_count", "valid_salary_count", "non_null_count"}:
                continue
            index = result.columns.index(measure)
            ranked = [(row, _number(row[index])) for row in result.rows]
            ranked = [(row, value) for row, value in ranked if value is not None]
            if not ranked:
                continue
            maximum = max(value for _, value in ranked)
            groups = ", ".join(_label(row[0]) for row, value in ranked if value == maximum) if section.query.dimension else ""
            prefix = "Highest " if section.query.dimension else ""
            metrics.append((prefix + human_label(measure), display_number(maximum), groups))
    return metrics[:4]


def section_result(query: DashboardQuery, result: QueryResult) -> QueryResult:
    """Use declared output roles, never infer a category from the first text column."""
    columns = ([query.dimension] if query.dimension else []) + list(query.measures)
    if (not columns or len(set(columns)) != len(columns)
            or any(column not in result.columns for column in columns)
            or any(column.casefold() in _SECTION_TAGS for column in result.columns)
            or any(len(row) != len(result.columns) for row in result.rows)):
        raise PolicyError(f"The {query.title} result does not match its declared analysis columns.")
    indices = [result.columns.index(column) for column in columns]
    rows = [[row[index] for index in indices] for row in result.rows]
    if query.dimension:
        rows = [[_clean_label(row[0]), *row[1:]] for row in rows]
        rows = [row for row in rows
                if row[0] is not None and any(value is not None for value in row[1:])]
    for index in range(bool(query.dimension), len(columns)):
        if any(row[index] is not None and _number(row[index]) is None for row in rows):
            raise PolicyError(f"The {query.title} measure contains nonnumeric values; no values were silently removed.")
    if not query.dimension and len(rows) > 1:
        raise PolicyError(f"The {query.title} analysis needs a dimension for multiple rows.")
    return QueryResult(columns, rows, result.affected_rows, result.truncated, result.elapsed_seconds)


def dashboard_recommendations(question: str) -> tuple[str, ...]:
    if not re.search(r"\b(?:recommend|actions?|worthwhile|worth|overpay|spending)\b", question, re.I):
        return ()
    if not re.search(r"\bsalar(?:y|ies)\b|\bpayroll\b|\bcompensation\b|\bemployees\b", question, re.I):
        return (
            "Investigate the leading and trailing groups in each comparison using the returned values. "
            "Confirm comparable units, periods and coverage before changing operations.",
            "Compare the requested measures with business targets and outcome data before deciding whether "
            "spending or other changes are worthwhile. Rankings alone do not establish causes or ROI.",
        )
    return (
        "Review the highest-spending department's headcount and average pay separately before changing compensation. "
        "A larger salary total alone does not show overpayment.",
        "Compare like-for-like roles, seniority and locations against salary bands and market benchmarks. "
        "If a pay premium is confirmed, review hiring mix and future increases rather than making blanket pay cuts.",
        "Whether spending is worthwhile cannot be established from salary and headcount alone. "
        "Link pay to department outcomes, productivity, retention and revenue or service targets. "
        "A performance rating alone is not financial ROI, and a current salary snapshot does not prove pay has increased.",
    )


def is_dashboard_request(question: str) -> bool:
    if not isinstance(question, str) or re.search(r"\bhow\s+(?:do|can|to)\b", question, re.I):
        return False
    if re.search(r"\b(?:don't|do not|never|avoid|no need to|not)\b.{0,30}"
                 r"\b(?:create|build|make|generate)\b.{0,30}\bdashboard\b", question, re.I):
        return False
    return bool(_DASHBOARD_CREATION_REQUEST.search(question))


def dashboard_title(question: str, result: QueryResult | None = None) -> str:
    if re.search(r"\bsalar(?:y|ies)\b|\bpayroll\b|\bcompensation\b", question, re.I):
        if len(question.split()) > 14:
            return "Workforce Compensation Dashboard"
    title = re.sub(r"^\s*(?:please\s+)?(?:create|build|make|generate)\s+(?:me\s+)?(?:an?\s+)?",
                   "", question, flags=re.I)
    title = re.sub(r"\bdashboard\b", "", title, flags=re.I)
    ignored = {"a", "an", "the", "me", "my", "for", "of", "about", "from", "using",
               "excel", "workbook", "sheet", "file", "data", "dataset", "source", "connected"}
    words = [word for word in re.findall(r"[A-Za-z0-9][A-Za-z0-9&'’-]*", title)
             if word.casefold() not in ignored]
    subject = " ".join(words).strip()
    if len(subject) < 2 or len(subject.split()) > 8 or subject.casefold() in {"insights", "dashboard"}:
        subject = _result_title(result)
    return (subject.title() + " Dashboard") if subject and len(subject) <= 54 else "Data Insights Dashboard"


def dashboard_metrics(result: QueryResult) -> list[tuple[str, str]]:
    if not result.rows or not result.columns or dashboard_has_mixed_sections(result):
        return []
    numeric = _numeric_columns(result)
    if len(result.rows) == 1:
        return [(human_label(result.columns[index]), display_number(result.rows[0][index]))
                for index in numeric[:4]]
    category = _category_column(result)
    if category is None or not numeric:
        return [("Groups returned", display_number(len(result.rows)))]
    measure = numeric[0]
    top = max(
        ((index, _number(row[measure])) for index, row in enumerate(result.rows)),
        key=lambda item: (float("-inf") if item[1] is None else item[1], -item[0]),
    )
    return [
        ("Groups returned", display_number(len(result.rows))),
        ("Leading group", _label(result.rows[top[0]][category])),
        (human_label(result.columns[measure]), display_number(result.rows[top[0]][measure])),
    ]


def dashboard_insights(result: QueryResult) -> tuple[str, ...]:
    if dashboard_has_mixed_sections(result):
        return ("This result mixes analysis sections. Create the dashboard again to calculate separate comparisons.",)
    if not result.rows or not result.columns:
        return ("No matching data was returned for this dashboard.",)
    numeric = _numeric_columns(result)
    if not numeric:
        return ("The result contains no safe numeric measure to summarize.",)
    category = _category_column(result)
    if category is None or len(result.rows) == 1:
        return tuple(f"{human_label(result.columns[index])}: {display_number(result.rows[0][index])}"
                     for index in numeric[:3])
    label = human_label(result.columns[category])
    insights = []
    for measure in numeric[:4]:
        ranked = [(index, _number(row[measure])) for index, row in enumerate(result.rows)]
        ranked = [(index, value) for index, value in ranked if value is not None]
        if not ranked:
            continue
        highest_value = max(value for _, value in ranked)
        lowest_value = min(value for _, value in ranked)
        highest = ", ".join(_label(result.rows[index][category]) for index, value in ranked
                            if value == highest_value)
        lowest = ", ".join(_label(result.rows[index][category]) for index, value in ranked
                           if value == lowest_value)
        metric = human_label(result.columns[measure])
        insights.append(f"Highest {metric}: {highest} ({display_number(highest_value)}).")
        if len(ranked) > 1:
            insights.append(f"Lowest {metric}: {lowest} ({display_number(lowest_value)}).")
    insights.append(f"{len(result.rows):,} {label.lower()} groups are shown.")
    return tuple(insights)


def dashboard_explanation(result: QueryResult) -> str:
    if dashboard_has_mixed_sections(result):
        return dashboard_insights(result)[0]
    if not result.rows:
        return "This dashboard query returned no matching rows, so there are no metrics or trends to interpret."
    numeric = _numeric_columns(result)
    category = _category_column(result)
    if category is not None and numeric:
        measure = human_label(result.columns[numeric[0]])
        summary = " ".join(dashboard_insights(result))
        explanation = (
            f"This dashboard compares {measure} across {len(result.rows)} returned "
            f"{human_label(result.columns[category]).lower()} groups. {summary} "
            "The charts and table use these returned values; units are not inferred."
        )
    elif len(result.rows) == 1 and numeric:
        values = "; ".join(f"{label}: {value}" for label, value in dashboard_metrics(result))
        explanation = f"This dashboard summarizes the requested result: {values}."
    else:
        explanation = (
            f"This dashboard shows {len(result.rows)} returned rows in its analysis table. "
            "The result does not contain a safe numeric measure for key comparisons."
        )
    if result.truncated:
        explanation += " The result is truncated; only the returned rows are shown."
    return explanation


def dashboard_chart_views(result: QueryResult) -> tuple[Visualization, ...]:
    if dashboard_has_mixed_sections(result):
        return ()
    category = _category_column(result)
    if category is None or len(result.rows) < 2:
        return ()
    views = []
    for measure in _numeric_columns(result):
        chart_result = QueryResult(
            [result.columns[category], result.columns[measure]],
            [[row[category], row[measure]] for row in result.rows],
            result.affected_rows, result.truncated, result.elapsed_seconds,
        )
        question = f"Compare {human_label(result.columns[measure])} by "
        question += f"{human_label(result.columns[category])} chart"
        visual = choose_visualization(chart_result, question)
        if visual.spec:
            views.append(visual)
    return tuple(views[:4])


def _number(value: object) -> Decimal | None:
    return decimal_value(value)


def _label(value: object) -> str:
    return "Not specified" if value is None else str(value)


def _clean_label(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        text = " ".join(value.split())
        return None if not text or _PLACEHOLDER_LABEL.match(text) else text
    return value


def dashboard_has_mixed_sections(result: QueryResult) -> bool:
    return any(column.casefold() in _SECTION_TAGS for column in result.columns)


def _result_title(result: QueryResult | None) -> str:
    if result is None:
        return ""
    numeric = _numeric_columns(result)
    category = _category_column(result)
    if category is not None and numeric:
        return f"{human_label(result.columns[numeric[0]]).title()} by {human_label(result.columns[category]).title()}"
    if numeric:
        return human_label(result.columns[numeric[0]]).title()
    if result.columns:
        return human_label(result.columns[0]).title()
    return ""


def _numeric_columns(result: QueryResult) -> list[int]:
    return [index for index, name in enumerate(result.columns)
            if not _IDENTIFIER.search(name)
            and any(_number(row[index]) is not None for row in result.rows)]


_PERIOD = re.compile(r"(?:^|_)(?:year|month|quarter|week|period|date)(?:$|_)", re.I)


def _category_column(result: QueryResult) -> int | None:
    text = next((index for index, name in enumerate(result.columns)
                 if _numeric_column(result, index) is False and not _IDENTIFIER.search(name)), None)
    if text is not None:
        return text
    # No text column (e.g. calendar_year + total_sales): compare across the time periods instead.
    return next((index for index, name in enumerate(result.columns)
                 if _PERIOD.search(name) and _numeric_column(result, index) is not None), None)


def _numeric_column(result: QueryResult, index: int) -> bool | None:
    values = [row[index] for row in result.rows if row[index] is not None]
    if not values:
        return None
    return all(_number(value) is not None for value in values)
