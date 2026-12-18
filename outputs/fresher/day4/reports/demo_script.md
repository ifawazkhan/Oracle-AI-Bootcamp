# 5-minute demo script

## Before you start (5 min before)
- [ ] Ollama is running (llama icon in the menu bar).
- [ ] `fresher/04_assistant.ipynb` is open and **Run All** has finished (the first AI answer is slower, so do it before the demo).
- [ ] An empty code cell is ready at the bottom for the live questions.
- [ ] These are open in tabs: `router_flow.png`, `chart1_sales_by_year.png`, `chart4_top5_countries.png`, `chart3_sales_by_category.png`.
- [ ] Font size is bigger (Cmd + "+") so the audience can read it.

---

## 1 · The business question (30 s)
> "I joined a sports-equipment company as an analyst. Leadership asked for two things: a review of 2019 to 2022 sales,
> and an assistant that answers questions from the **data** and from the **documentation**, and **never makes things up**.
> The data is Oracle's Sales History sample: 918,843 sales, $98.2 million."

*(Show `router_flow.png`.)*
> "My assistant has a router: number questions go to the data, 'what does it mean' questions go to the documents."

## 2 · Three insights with charts (2 min, ~40 s each)
**Insight 1: record year after a dip** *(chart1_sales_by_year)*
> "Sales fell 7.7% in 2020, then grew to a record $28.14 million in 2022, up 18.4%. Soccer and Golf drove that growth.
> Next step: plan 2023 targets around those two categories."

**Insight 2: one country is half the business** *(chart4_top5_countries)*
> "The USA alone brings in 53.9% of revenue, almost six times Germany. That's a risk: if US sales drop, the whole company feels it.
> Next step: test growth campaigns in Germany, Japan and the UK."

**Insight 3: a few products earn most of the money** *(chart3_sales_by_category)*
> "Golf is the number-2 category with only 2 products, because one golf caddy earns 15.3% of all sales. The top 10 of 72 products
> earn two-thirds of the money. Next step: protect stock and supply for those top sellers."

## 3 · Live: 2 data + 2 document questions (1 min 15 s)
Type each one in the empty cell and run it. Say what to look for **before** it appears.
```python
print(ask("Which channel had the highest total sales?"))
```
> "This went to the data: Direct Sales, $57.88 million."
```python
print(ask("Which country had the highest total sales?"))
```
> "Data again: USA $52.91 million, matching my chart."
```python
print(ask("Which tables are partitioned?"))
```
> "This one went to the documents. It answers costs and sales, and the **[S1]** shows which section it read."
```python
print(ask("Which view does the SH schema include?"))
```
> "profits, again with its source."

## 4 · Live: the question it must refuse (20 s)
```python
print(ask("Who is the CEO of the fictional SH sample company?"))
```
> "The documents don't say, so it answers 'I could not find this'. A normal chatbot would invent a name.
> Refusing is a feature: no source, no answer."

## 5 · One failure and what I learned (40 s)
```python
print(ask("How much did we sell in Germany?"))
```
> "This one fails. The answer is in the data, but my router uses keyword rules and 'sell' isn't one of its clue words,
> so it sent the question to the documents, which correctly said 'not found'.
> What I learned: keyword rules only know the words you give them. With one more day, I'd let the AI choose the path
> and use meaning-based search, which also fixes 'model' versus 'models' in the document search."

## Close (10 s)
> "Results: 10 of 10 test questions correct, 5 of 6 document questions, every number matches the answer key. Thank you, questions?"

---

## Backup plan
| If… | Do this |
|---|---|
| Ollama doesn't answer | Say "the AI is offline, so it shows the sources instead" (search-only mode) and read the answer from `[S1]` |
| A cell errors | Kernel → Restart, Run All, try again; or show the saved outputs in `outputs/fresher/day4/notebook/` |
| You run out of time | Skip insight 3; never skip the refusal (4) |

## Likely questions from the audience
| Question | Short answer |
|---|---|
| "Is this Oracle's real revenue?" | No. SH is a fictional sample company; the numbers are not Oracle Corporation's. |
| "How do you know the numbers are right?" | Control totals: 918,843 rows and $98,205,831.21 match the answer key; every number was re-checked. |
| "Why a local AI and not ChatGPT?" | It runs offline and free, and no company data leaves the laptop. |
| "Why does it say 'not found' so often?" | It may only use the documents. When they don't contain the answer, refusing is correct. |
| "What is TF-IDF?" | Word-matching search that gives more weight to rare, specific words. |
