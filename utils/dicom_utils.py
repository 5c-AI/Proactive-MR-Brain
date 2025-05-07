import os
import zipfile
import pydicom
import SimpleITK as sitk
from typing import Dict, Union, Tuple

def extract_zip_file(zip_path: str, extract_path: str) -> bool:
    """
    Extracts a zip file to the specified path.
    """
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_path)
        return True
    except zipfile.BadZipFile:
        print(f"Error: {zip_path} is not a valid zip file.")
        return False

def get_dicom_paths(study_id: str) -> Tuple[str, str, str]:
    """
    Gets the relevant paths for DICOM processing.
    """
    cwd = os.getcwd()
    dicom_dir = os.path.join(cwd, "input_scans", "dicom", study_id)
    zip_dir = os.path.join(cwd, "input_scans", "zip")
    zip_file = os.path.join(zip_dir, f"{study_id}.zip")
    return dicom_dir, zip_dir, zip_file

def read_dicom_metadata(dicom_path: str) -> Dict[str, Union[str, None]]:
    """
    Reads metadata from a DICOM file.
    Only proceeds if scan is T1-weighted, 3D acquisition, and has age/gender info.
    Also extracts SeriesInstanceUID (series_iuid).
    """
    result = {
        "age": None,
        "gender": None,
        "series_iuid": None
    }
    try:
        ds = pydicom.dcmread(dicom_path)
        if not hasattr(ds, 'SeriesDescription'):
            return result
        series_desc = ds.SeriesDescription.lower()
        if not ('t1' in series_desc or 't1w' in series_desc):
            return result
        if not hasattr(ds, 'MRAcquisitionType') or ds.MRAcquisitionType != '3D':
            return result
        if not (hasattr(ds, 'PatientAge') and hasattr(ds, 'PatientSex')):
            return result
        result["age"] = ds.PatientAge
        result["gender"] = ds.PatientSex
        if hasattr(ds, 'SeriesInstanceUID'):
            result["series_iuid"] = ds.SeriesInstanceUID
    except Exception:
        return result
    return result

def convert_dicom_to_nifti_with_spacing(dicom_folder, sitk_output_folder, study_id):
    """
    Converts DICOM files to NIfTI format while preserving spacing information.
    """
    os.makedirs(sitk_output_folder, exist_ok=True)
    all_files = sorted(os.path.join(dicom_folder, f) for f in os.listdir(dicom_folder))
    dicom_files = []
    for file in all_files:
        try:
            pydicom.dcmread(file, stop_before_pixels=True)
            dicom_files.append(file)
        except Exception:
            continue
    if not dicom_files:
        print(f"No valid DICOM files found in {dicom_folder}")
        return None
    output_path = os.path.join(sitk_output_folder, f"{study_id}.nii.gz")
    if len(dicom_files) == 1:
        ds = pydicom.dcmread(dicom_files[0])
        try:
            pixel_array = ds.pixel_array
            if pixel_array.ndim == 3 and min(pixel_array.shape) > 1:
                sitk_img = sitk.GetImageFromArray(pixel_array)
                sitk.WriteImage(sitk_img, output_path)
                print(f"[{study_id}] Multi-frame DICOM converted to NIfTI at {output_path}")
                return output_path
        except Exception as e:
            print(f"[{study_id}] Failed to convert single multi-frame DICOM: {e}")
            return None
    try:
        reader = sitk.ImageSeriesReader()
        series_IDs = reader.GetGDCMSeriesIDs(dicom_folder)
        if not series_IDs:
            print(f"[{study_id}] No DICOM series found in {dicom_folder}")
            return None
        file_names = reader.GetGDCMSeriesFileNames(dicom_folder, series_IDs[0])
        reader.SetFileNames(file_names)
        image = reader.Execute()
        spacing = image.GetSpacing()
        sitk.WriteImage(image, output_path)
        print(f"[{study_id}] NIfTI saved at {output_path} with spacing {spacing}")
        return output_path
    except Exception as e:
        print(f"[{study_id}] NIfTI conversion failed: {e}")
        return None 