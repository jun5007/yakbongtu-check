[한국어](./README.md) | **English**

# Medication Bag Safety Check

**Medication bag checker using Korean public drug-safety (DUR) data** · Individual project

Photograph medication bags from several clinics, or type the drug names, and the app lists combinations that should not be taken together and drugs that need caution in older adults, with the public-data source for each alert. This is a personal project, not a competition entry.

> **This is not a diagnosis or a prescription.** An empty result does not mean the drugs are safe. It means no registered information was found. Do not stop taking a medicine on your own; ask a doctor or pharmacist.

![Result screen after reading a mock medication bag](docs/images/result.png)

The bag in this example is a mock-up made for practice, not a real prescription. The app and the linked documents are in Korean.

## At a Glance

| Item | Details |
|---|---|
| Problem | Caregivers whose parents visit several clinics may not know what to ask the pharmacist |
| Data | DUR (Drug Utilization Review) lists from two Korean public agencies: 10,919 products and 514,396 contraindicated pairs |
| Checks | Contraindicated pairs, duplicate ingredients, duplicate NSAIDs, age restrictions, cautions for older adults |
| What worked | All 300 sampled contraindicated pairs and all 300 other pairs matched the source data |
| What did not | **Only 6.9% of licensed over-the-counter drugs can be found, and no advantage over asking a pharmacist was established** |

## How It Works

```mermaid
flowchart LR
  P["Bag photo"] --> O["PaddleOCR<br/>reads the text"]
  T["Typed names"] --> S
  O --> S["TF-IDF<br/>three product candidates"]
  S --> U["User picks one"]
  U --> D["DUR list lookup<br/>no AI used"]
  D --> R["Reason, source and<br/>questions for the pharmacist"]
```

| Risk | Safeguard |
|---|---|
| AI makes up a risk judgment | Alerts come only from the public lists; AI is not used to judge risk |
| A misread photo leads to the wrong drug | Names read from a photo are never confirmed automatically; the user picks the product |
| A drug in the photo is missed | The app shows how many lines it read and asks the user to compare them with the bag |
| No alert is taken to mean safe | The app says that an empty result does not mean the drugs are safe |
| Personal information on the bag | Photos and typed text are not saved |

## Results

| Metric | Value | Record |
|---|---:|---|
| Contraindicated pairs found, with the same reason as the source | 300/300 | EXP-002 |
| Other pairs with no alert | 300/300 | EXP-002 |
| Duplicate-ingredient alerts for pairs sharing an ingredient code | 6,785/6,787 | EXP-004 |
| Drugs in the top three candidates from mock bag photos (hard conditions) | 98.0% (50/51) | EXP-003 |
| Names with one typo found in the top three (4.8% with exact matching) | 96.8% | EXP-001 |
| Licensed over-the-counter drugs the app can find | **6.9%** (1,044/15,072) | EXP-005 |
| Licensed prescription drugs the app can find | **28.9%** (9,183/31,778) | EXP-005 |

Name search was measured with artificial typos, and photo reading with computer-drawn mock bags. **Performance on real medication bags has not been measured.** Methods and limits are in the [experiment log](docs/04_experiments/EXPERIMENT_TRACKING.md) (Korean).

## What I Learned from Using It

I tried the app with drugs sold at a pharmacy and came to these conclusions. Details are in the [retrospective](docs/RETROSPECTIVE.md) (Korean).

- **Many drugs sold at pharmacies are not in the list.** The name list was built from files that contain only drugs with a registered caution.
- **The cautions read much the same.** The 1,591 drugs with an older-adult caution share just 47 texts.
- **Asking a pharmacist solves the problem anyway, so the app did not feel very helpful.**

## Data

| Dataset | Provider | Used for |
|---|---|---|
| [DUR drug lists](https://www.data.go.kr/data/15127983/fileData.do) | Health Insurance Review & Assessment Service (HIRA) | Contraindicated pairs, older-adult cautions, age restrictions |
| [Contraindicated drug pairs](https://www.data.go.kr/data/15089525/fileData.do) | Korea Institute of Drug Safety & Risk Management | Contraindicated pairs |
| [Standard drug codes](https://www.data.go.kr/data/15067462/fileData.do) | HIRA | Measuring how many drugs can be found |

The source files are too large for this repository. The script below downloads them without a login or API key.

## Built With

Python, pandas, scikit-learn (TF-IDF), PaddleOCR, SQLite, Streamlit, pytest

## Run

These commands are for the Windows Command Prompt. Installation, the app and photo reading were checked on Windows with Python 3.11; downloading and preparing the data were checked on Linux.

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-ocr.txt

python scripts\download_data.py
python scripts\build_db.py

set PADDLE_PDX_CACHE_HOME=D:\ocr_models
streamlit run app.py
```

- The data is about 190 MB. Dropped connections are retried automatically.
- `requirements-ocr.txt` is needed only for reading photos.
- `PADDLE_PDX_CACHE_HOME` is where the text-recognition models (about 19 MB) are stored. A path without Korean characters is safer.

## Tests

```bat
python -m pytest
python scripts\verify_against_raw.py
```

The automated tests use a small dataset of made-up drug names and replace the photo-reading model with fixed output. The second command compares the app's results with the downloaded source files.

## Limitations

- Only products in the DUR lists can be found, which is 21.8% of licensed drugs. Anything else is shown as not in the list.
- Products with the same name but different packaging or strength are checked together, so alerts can be broader than necessary.
- Duplicates within a drug class are checked only for NSAIDs. Pregnancy and dosage cautions are not checked.
- Other services already find contraindicated drugs from photos of prescriptions or medication bags ([comparison](docs/01_planning/PLAN.md), Korean).

## Structure

```text
app.py               Streamlit screen
src/yakcheck/        data preparation, name search, checks, ingredient comparison, photo reading
scripts/             data download, comparison with source data, measurements
tests/               automated tests
docs/                plan, data notes, experiment log, retrospective, contribution log (Korean)
```

## Contribution and AI Use

This is a personal project, not a competition entry. I chose the topic and direction, installed and used the app myself, and found errors and limitations. Claude was used for data research, code, tests, measurements and documentation. An itemized record is in the [contribution log](docs/CONTRIBUTION_LOG.md) (Korean).

## Terms of Use

No open-source license has been assigned. Please ask before reusing the code. Public data is subject to each provider's terms, and external libraries to their own licenses.
