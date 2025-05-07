import os
import glob
import psycopg2
import json
from dotenv import load_dotenv
from utils.dicom_utils import extract_zip_file, get_dicom_paths, read_dicom_metadata, convert_dicom_to_nifti_with_spacing
from utils.segmentation_utils import run_brain_segmentation, read_input_volumes
from utils.percentile_utils import get_age_gender_group_id_from_db, get_population_volumes, compute_percentiles
import pandas as pd

def get_db_connection():
    load_dotenv()
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT")
    )

def get_percentiles_from_db(conn, study_id):
    with conn.cursor() as cur:
        cur.execute("SELECT percentile_calculations FROM mr_brain_age.calculated_percentile WHERE study_id = %s", (study_id,))
        row = cur.fetchone()
        if row and row[0]:
            percentiles = row[0]
            cur.execute("SELECT age, gender, series_iuid FROM mr_brain_age.predicted_volumes WHERE study_id = %s", (study_id,))
            meta = cur.fetchone()
            return {
                "age": meta[0] if meta else None,
                "gender": meta[1] if meta else None,
                "series_iuid": meta[2] if meta else None,
                "percentiles": percentiles
            }
    return None

def get_predicted_volumes_from_db(conn, study_id):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM mr_brain_age.predicted_volumes WHERE study_id = %s", (study_id,))
        row = cur.fetchone()
        if row:
            colnames = [desc[0] for desc in cur.description]
            meta = dict(zip(colnames, row))
            volume_labels = [c for c in colnames if c not in {"study_id", "series_iuid", "age", "gender", "age_gender_groups_id", "created_at", "updated_at"}]
            input_vols = pd.Series([meta[l] for l in volume_labels], index=volume_labels)
            return meta, input_vols
    return None, None

def insert_predicted_volumes(conn, study_id, series_iuid, age, gender, input_vols):
    age_gender_groups_id = get_age_gender_group_id_from_db(age, gender, conn)
    columns = ["study_id", "series_iuid", "age", "gender", "age_gender_groups_id"] + list(input_vols.index)
    values = [study_id, series_iuid, age, gender, age_gender_groups_id] + [float(input_vols[label]) for label in input_vols.index]
    col_str = ', '.join(f'"{col}"' for col in columns)
    placeholder_str = ', '.join(['%s'] * len(values))
    with conn.cursor() as cur:
        cur.execute(f"""
            INSERT INTO mr_brain_age.predicted_volumes ({col_str})
            VALUES ({placeholder_str})
            ON CONFLICT (study_id) DO NOTHING
        """, values)
        conn.commit()

def insert_calculated_percentiles(conn, study_id, percentiles):
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO mr_brain_age.calculated_percentile (study_id, percentile_calculations)
            VALUES (%s, %s)
            ON CONFLICT (study_id) DO NOTHING
        """, (study_id, json.dumps(percentiles)))
        conn.commit()

def calculate_and_store_percentiles(conn, study_id, age, gender, input_vols):
    group_id = get_age_gender_group_id_from_db(age, gender, conn)
    percentiles = None
    if group_id:
        population_df = get_population_volumes(group_id, conn, input_vols.index)
        percentiles = compute_percentiles(input_vols, population_df)
    insert_calculated_percentiles(conn, study_id, percentiles)
    return percentiles

def process_from_txt_file(conn, study_id):
    volume_file = os.path.join("output_volume", str(study_id), "FinalVolTxt", f"{study_id}_label_volumes.txt")
    if not os.path.exists(volume_file):
        return None
    input_vols = read_input_volumes(volume_file)
    dicom_dir, _, _ = get_dicom_paths(str(study_id))
    dicom_files = glob.glob(os.path.join(dicom_dir, "**/*"), recursive=True)
    meta = {"age": None, "gender": None, "series_iuid": None}
    if dicom_files:
        meta = read_dicom_metadata(dicom_files[0])
    insert_predicted_volumes(conn, study_id, meta.get("series_iuid"), meta.get("age"), meta.get("gender"), input_vols)
    age_gender_groups_id = get_age_gender_group_id_from_db(meta.get("age"), meta.get("gender"), conn)
    percentiles = calculate_and_store_percentiles(conn, study_id, meta.get("age"), meta.get("gender"), input_vols)
    return {
        "age": meta.get("age"),
        "gender": meta.get("gender"),
        "series_iuid": meta.get("series_iuid"),
        "age_gender_groups_id": age_gender_groups_id,
        "percentiles": percentiles
    }

def process_from_predicted_volumes(conn, study_id):
    meta, input_vols = get_predicted_volumes_from_db(conn, study_id)
    if meta is None:
        return None
    percentiles = calculate_and_store_percentiles(conn, study_id, meta.get("age"), meta.get("gender"), input_vols)
    return {
        "age": meta.get("age"),
        "gender": meta.get("gender"),
        "series_iuid": meta.get("series_iuid"),
        "age_gender_groups_id": meta.get("age_gender_groups_id"),
        "percentiles": percentiles
    }

def process_from_nii_file(conn, study_id):
    nii_file = os.path.join("input_scans", "sitk", str(study_id), f"{study_id}.nii.gz")
    if not os.path.exists(nii_file):
        return None
    output_dir = os.path.join("output_volume", str(study_id))
    os.makedirs(output_dir, exist_ok=True)
    success = run_brain_segmentation(os.path.dirname(nii_file), output_dir)
    if success:
        return process_from_txt_file(conn, study_id)
    return None

def process_from_dicom(conn, study_id):
    dicom_dir, _, _ = get_dicom_paths(str(study_id))
    if not os.path.isdir(dicom_dir):
        return None
    sitk_dir = os.path.join("input_scans", "sitk", str(study_id))
    os.makedirs(sitk_dir, exist_ok=True)
    nifti_path = convert_dicom_to_nifti_with_spacing(dicom_dir, sitk_dir, str(study_id))
    if nifti_path:
        return process_from_nii_file(conn, study_id)
    return None

def process_from_zip(conn, study_id):
    _, _, zip_file = get_dicom_paths(str(study_id))
    if not os.path.isfile(zip_file):
        return None
    dicom_dir, _, _ = get_dicom_paths(str(study_id))
    os.makedirs(dicom_dir, exist_ok=True)
    if extract_zip_file(zip_file, dicom_dir):
        return process_from_dicom(conn, study_id)
    return None

def process_study(study_id):
    study_id_int = int(study_id)
    conn = get_db_connection()
    try:
        # 1. Check if percentiles already present
        result = get_percentiles_from_db(conn, study_id_int)
        if result:
            return result
        # 2. Check if predicted_volumes present
        result = process_from_predicted_volumes(conn, study_id_int)
        if result:
            return result
        # 3. Check for txt file in output_volume
        result = process_from_txt_file(conn, study_id_int)
        if result:
            return result
        # 4. Check for nii.gz in sitk
        result = process_from_nii_file(conn, study_id_int)
        if result:
            return result
        # 5. Check for dicom
        result = process_from_dicom(conn, study_id_int)
        if result:
            return result
        # 6. Check for zip
        result = process_from_zip(conn, study_id_int)
        if result:
            return result
        # 7. Not found
        return {"error": f"No data found for study_id: {study_id}"}
    finally:
        conn.close() 