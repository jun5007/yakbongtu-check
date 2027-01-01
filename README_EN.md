[한국어](./README.md) | **English**

# Medication Bag Safety Check

**Medication bag checker using Korean public drug-safety (DUR) data** · Individual project

The app gathers medicines from several clinics and pharmacies into one list, from photos or typed names, finds registered contraindications and cautions with their public-data source, and prepares questions for the pharmacist. This is an individual self-directed learning project, not a competition entry or capstone.

> **This is not a diagnosis or a prescription.** An empty result does not mean the drugs are safe. It may indicate no registered information was found or that data were insufficient. Do not stop taking a medicine on your own; ask a doctor or pharmacist.

![Result screen after reading a mock medication bag](docs/images/result.png)

The bag in this example is a mock-up made for practice, not a real prescription. The app and the linked documents are in Korean.

## At a Glance

| Item | Details |
|---|---|
| Problem | Caregivers whose parents visit several clinics may not know what to ask the pharmacist |
| Data | 46,850 licensed drugs (HIRA standard codes) and DUR (Drug Utilization Review) rules, including 514,396 contraindicated pairs, stored separately and linked by code |
| Checks | Contraindicated pairs, age restrictions, cautions for older adults, duplicate ingredients, duplicate NSAIDs, same drug class |
| Output | One medicine list showing where each drug came from, questions for the pharmacist, a printable summary |
| What worked | OTC name-catalog inclusion rose from 6.9% to 100% in the standard-code snapshot; 600 sampled pairs matched the source |
| What did not | **For 81.9% of over-the-counter items there is insufficient data to check contraindications; whether the app helps in practice has not been established** |

## How It Works

```mermaid
flowchart LR
  P["Bag photo"] --> O["PaddleOCR<br/>reads the text"]
  T["Typed names"] --> S
  O --> S["Name search<br/>46,850 licensed drugs"]
  S --> U["User picks one"]
  U --> D["DUR list lookup<br/>no AI used"]
  D --> R["Combined list, reasons, sources,<br/>questions, printable summary"]
```

Each drug gets a separate status, so that "unknown" is never shown as "none".

| Step | Status |
|---|---|
| Name search | Drug confirmed · Several candidates · Not identified |
| Check | DUR rule found · No matching DUR rule found in the current data · Not enough data to check |

| Risk | Safeguard |
|---|---|
| AI makes up a risk judgment | Alerts come only from the public lists; AI is not used to judge risk |
| A misread photo or typed typo leads to the wrong drug | Candidates are never confirmed automatically, even for a unique exact manual match; the user picks the product |
| A drug in the photo is missed | The app shows how many lines it read and asks the user to compare them with the bag |
| No alert is taken to mean safe | The app says that an empty result does not mean the drugs are safe, and marks drugs with unknown ingredients as "not enough data" |
| Drugs with a different strength or maker are treated as the same | Each licensed item is kept separate; when several share a name, the user chooses by maker and strength |
| Personal information on the bag | Photos and typed text are not saved |

## Results

| Metric | Before (V1) | After (V2) | Record |
|---|---:|---:|---|
| Over-the-counter drugs that can be found by name | 6.9% (1,044/15,072) | **100%** | EXP-005, 007 |
| Prescription drugs that can be found by name | 28.9% (9,183/31,778) | **100%** | EXP-005, 007 |
| Over-the-counter / prescription drugs for which the app can say whether a DUR rule exists | 6.9% / 28.9% | **18.1% / 57.8%** | EXP-007 |
| Names with nine kinds of error, top 1 / top 3 (same list of 47,006) | 92.4% / 98.0% | **93.9% / 98.4%** | EXP-006 |
| Typos that happened to spell another drug's name | 0.4% | 0.4% | EXP-006 |
| Name search time, mean / 95th percentile | 21.8 / 29.8 ms | 16.5 / 19.1 ms | EXP-006 |
| Mock bags (hard conditions), top 3 | 50/51 | 56/56 (different bags) | EXP-003, 008 |
| Contraindicated / other pairs matching the source | 300/300, 300/300 | 300/300, 300/300 | EXP-002 |

Name search was measured with artificial typos, and photo reading with computer-drawn mock bags. The 100% figure is name-catalog inclusion in the standard-code snapshot, not real-world identification or safety-check accuracy. In the original V2 evaluation, four of 900 synthetic queries (about 0.4%) were incorrectly auto-selected when a typo exactly matched another product. The current change requires explicit product selection even for an exact manually entered name. New real-user identification accuracy has not been measured. Verify the product and strength yourself. **Performance on real medication bags has not been measured.** Methods and limits are in the [experiment log](docs/04_experiments/EXPERIMENT_TRACKING.md) (Korean).

## What I Learned from Using It

I tried V1 with drugs sold at a pharmacy and noticed three things, which became the starting point for V2.

- **Many drugs sold at pharmacies are not in the list.** → The name list now covers all licensed drugs.
- **The cautions read much the same.** → Similar cautions and questions are grouped. The source texts themselves are still similar.
- **Asking a pharmacist solves the problem anyway.** → Instead of giving verdicts, the app now prepares a list and questions to take to the pharmacist. Whether this helps in practice is still unknown.

Details are in the [retrospective](docs/RETROSPECTIVE.md) (Korean).

## Data

| Dataset | Provider | Used for |
|---|---|---|
| [DUR drug lists](https://www.data.go.kr/data/15127983/fileData.do) | Health Insurance Review & Assessment Service (HIRA) | Contraindicated pairs, older-adult cautions, age restrictions |
| [Contraindicated drug pairs](https://www.data.go.kr/data/15089525/fileData.do) | Korea Institute of Drug Safety & Risk Management | Contraindicated pairs |
| [Standard drug codes](https://www.data.go.kr/data/15067462/fileData.do) | HIRA | Name search, ingredient codes, ATC codes |

The source files are too large for this repository. The script below downloads them without a login or API key.

## Built With

Python, pandas, scikit-learn (TF-IDF), RapidFuzz (edit distance), PaddleOCR, SQLite, Streamlit, pytest

## Run

These commands are for the Windows Command Prompt. V1 installation, app execution and photo reading were checked on Windows with Python 3.11. V2 data preparation and automated tests were checked on Linux; the full V2 Windows run is unverified.

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-ocr.txt

python scripts\download_data.py
python scripts\build_db.py

set PADDLE_PDX_CACHE_HOME=D:\ocr_models
streamlit run app.py
```

- The data is about 245 MB. Dropped connections are retried automatically.
- `requirements-ocr.txt` is needed only for reading photos.
- `PADDLE_PDX_CACHE_HOME` is where the text-recognition models (about 19 MB) are stored. A path without Korean characters is safer.

## Tests

```bat
python -m pytest
python scripts\verify_against_raw.py
python scripts\verify_peers.py
```

V2 development-environment results record 69 passing tests; the [post-merge GitHub Actions run](https://github.com/jun5007/yakbongtu-check/actions/runs/53128522415) (Ubuntu/Python 3.11) reports 68 passed, one skipped. The automated tests use a small dataset of made-up drug names and replace the photo-reading model with fixed output. The other two commands need the downloaded data; they compare the app's results with the source files and check the method of extending rules by ingredient code.

## Limitations

- 81.9% of over-the-counter drugs and 42.2% of prescription drugs are shown as "not enough data", due to missing ingredient information and rule-linkage limitations. Overlaps between a cold remedy and a painkiller, for example, may be missed.
- For 1,242 items outside the DUR lists, the app shows the rules of other products with the same ingredient code, and says so in the result.
- The drug-class check compares ATC codes and is not the official DUR therapeutic-duplication check. Pregnancy and dosage cautions are not checked.
- HIRA offers its own medication-history service; no direct comparison of current features or accuracy was conducted ([comparison](docs/01_planning/PLAN.md), Korean).
- Other services already find contraindicated drugs from photos of prescriptions or medication bags ([comparison](docs/01_planning/PLAN.md), Korean).

## Structure

```text
app.py               Streamlit screen
src/yakcheck/        data preparation, name search, checks, ingredient comparison, photo reading, printable summary
scripts/             data download, comparison with source data, measurements
tests/               automated tests
docs/                plan, data notes, experiment log, retrospective, contribution log (Korean)
```

## Contribution and AI Use

This is a personal project, not a competition entry. I chose the topic and defined the problem, installed and used the app myself, found errors and limitations, and decided what to improve. Claude was used for data research, code, tests, measurements and documentation. An itemized record is in the [contribution log](docs/CONTRIBUTION_LOG.md) (Korean).

## Terms of Use

No open-source license has been assigned. Please ask before reusing the code. Public data is subject to each provider's terms, and external libraries to their own licenses.

### Ingredient coverage preparation (2027-01-01)
The [MFDS drug approval API](https://www.data.go.kr/data/15095677/openapi.do) can supply ingredient data, but authenticated records have not been acquired. A read-only audit tool accepts a locally authorized UTF-8 CSV with `item,ingredient`, checks exact nine-digit product IDs, and reports possible missing fills, conflicts, unmatched IDs and differences from known text by product type. Run `python scripts/audit_ingredient_export.py --db data/processed/dur.sqlite --csv data/raw/authorized_ingredients.csv`. Three synthetic tests passed; no database changes, real coverage improvements, clinical validation or real-photo OCR evaluation are claimed.
