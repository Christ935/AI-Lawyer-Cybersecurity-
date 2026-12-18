# Dataset audit — actual user-supplied Excel files

## Ahkam — `final_ahkam_dataset.xlsx`

- **1,607** nonempty records, one worksheet, data range `A1:G1608`.
- Columns: `page`, `ruling_number`, `ruling_year`, `ruling_date`, `court_name`, `clean_keywords`, `clean_text`.
- All 1,607 court names in the provided data are `محكمة الجنايات`.
- 3 blank `clean_text` cells, 5 blank `clean_keywords` cells, 2 blank ruling years.
- Median `clean_text` length: approximately 366 characters. Therefore many records are **summaries**, not full verdicts.
- Some ruling numbers repeat across years; `ruling_number` alone is not a unique key.
- `page` is an original source document page number and **not** a direct law reference.

## Mawad — `mawad_full_dataset.xlsx`

- **151** nonempty records, one worksheet, data range `A1:E152`.
- Columns: `law_name`, `article_number`, `start_date`, `full_text`, `article_url`.
- The records are drawn from **13** named legal sources; 106 records are labelled `قانون العقوبات` (Penal Code).
- Each row carries an article URL from `legallaw.ul.edu.lb`; these were supplied in the dataset, not independently checked for availability or current legal validity.
- At least some `full_text` cells include a current-looking passage **plus several historical versions** in one field.
- `start_date` is source metadata, **not enough to confirm** the current applicability of an article.
- Article numbers can overlap between different laws; linking solely by numeric ID may be ambiguous.

## How the two datasets connect

The provided schemas show **no explicit foreign key** between Ahkam and Mawad. This application uses two defensible but imperfect bridges:

1. **Article number mentions** from summarized rulings, with law-identity uncertainty visibly noted.
2. **Semantic/lexical similarity** between a user question, statute, and historical ruling.

Do not represent those as a verified relational join. A stronger future release would add verified human-labelled citation links and the exact full court rulings.

## Scope limitation

This is **not all Lebanese law**. A safer initial scope is **criminal-law research**, especially forgery, theft, fraud, firearms, drugs, evidentiary issues, and similar matters represented in the files. The app must refuse to invent labor, family, tax, or civil law articles not found in its corpus.
