# BrainMR Pipeline

## Overview

This project processes brain MRI studies, extracting DICOM data, converting to NIfTI, running segmentation, and calculating percentile statistics for brain structures. It is designed for robust, automated, and database-integrated analysis of brain MRI data.

---

## Pipeline Flow

```mermaid
flowchart TD
    A[Start: Provide study_id] --> B{Percentiles in DB?}
    B -- Yes --> Z[Return percentiles]
    B -- No --> C{Predicted Volumes in DB?}
    C -- Yes --> Y[Calculate and store percentiles, return]
    C -- No --> D{TXT file in output_volume?}
    D -- Yes --> X[Read volumes, insert, calculate percentiles, return]
    D -- No --> E{NIfTI in sitk?}
    E -- Yes --> F[Run segmentation, process TXT, return]
    E -- No --> G{DICOM in input_scans?}
    G -- Yes --> H[Convert to NIfTI, run segmentation, process TXT, return]
    G -- No --> I{ZIP in input_scans?}
    I -- Yes --> J[Extract ZIP, process DICOM, ...]
    I -- No --> K[Error: No data found]
```

---

## Percentile Calculation Flow

```mermaid
flowchart TD
    A[Get subject's brain structure volumes] --> B[Get subject's age and gender]
    B --> C[Find matching age/gender group in DB]
    C --> D[Fetch population volumes for group]
    D --> E[For each structure:]
    E --> F[Calculate percentile: compare subject's value to population]
    F --> G[Store percentiles in DB]
    G --> H[Return percentiles]
```

---

## How to Use

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Set up your `.env` file** with your database credentials.
3. **Run the pipeline:**
   ```bash
   python main.py <study_id>
   ```
   Or just `python main.py` and enter the study ID when prompted.

---

## Directory Structure (Key Parts)

```
Prod-BrainMR/
├── main.py
├── requirements.txt
├── utils/
├── input_scans/
├── output_volume/
└── ...
```

---

## What Happens Internally

- Checks if results already exist in the database.
- If not, tries to find and process the next available data type (predicted volumes, TXT, NIfTI, DICOM, ZIP).
- Converts and processes files as needed.
- Runs segmentation using Docker.
- Calculates and stores percentiles for brain structures.

---

## Requirements
- Python 3.7+
- Docker (for segmentation)
- PostgreSQL database

---

## Environment Variables Example

```
DB_NAME=proactive
DB_USER=postgres
DB_PASSWORD=yourpassword
DB_HOST=yourhost
DB_PORT=5432
```

---

## Contact
For more details, see the code in the `utils/` directory or contact the project maintainer.