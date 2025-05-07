import pandas as pd
from scipy.stats import percentileofscore

def parse_age_to_years(age_str):
    """Converts DICOM age strings (e.g., '054Y', '008M') to float years."""
    age_str = age_str.strip().upper()
    if age_str.endswith('Y'):
        return int(age_str[:3])
    elif age_str.endswith('M'):
        return round(int(age_str[:3]) / 12.0, 2)
    elif age_str.endswith('W'):
        return round(int(age_str[:3]) / 52.0, 2)
    return None

def get_age_gender_group_id_from_db(age, gender, conn):
    age_years = parse_age_to_years(age)
    if age_years is None or gender not in {'M', 'F'}:
        return None
    age_years = min(age_years, 80)  # Cap age at 80
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id FROM mr_brain_age.age_gender_groups
            WHERE gender = %s
            AND %s BETWEEN CAST(split_part(age_group, '-', 1) AS INTEGER)
                        AND CAST(split_part(age_group, '-', 2) AS INTEGER)
            LIMIT 1
        """, (gender, age_years))
        result = cur.fetchone()
    return result[0] if result else None

def get_population_volumes(group_id, conn, structure_labels):
    col_str = ", ".join(f'"{col}"' for col in structure_labels)
    query = f"""
        SELECT {col_str}
        FROM mr_brain_age.patient_scan ps
        JOIN mr_brain_age.scan_volumes sv ON ps.study_id = sv.study_id
        WHERE ps.age_gender_groups_id = %s
    """
    return pd.read_sql(query, conn, params=(group_id,))

def compute_percentiles(input_vols, population_df):
    return {
        col: percentileofscore(population_df[col].dropna(), input_vols[col], kind='rank')
        for col in input_vols.index
    } 