import os
import subprocess
import pandas as pd

def run_brain_segmentation(input_dir: str, output_dir: str) -> bool:
    """
    Run brain segmentation using Docker container.
    """
    docker_cmd = f"sudo docker run -i --rm --gpus all " \
                f"-v {input_dir}:/INPUTS/ " \
                f"-v {output_dir}:/OUTPUTS/ " \
                f"masidocker/public:deep_brain_seg_v1_1_0 /extra/run_deep_brain_seg.sh"
    try:
        subprocess.run(docker_cmd, shell=True, check=True)
        print(f"Brain segmentation completed for input: {input_dir}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Brain segmentation failed for input {input_dir}: {e}")
        return False

def read_input_volumes(file_path):
    """
    Reads label names and corresponding volumes from a SLANT output .txt file.
    Assumes the file has three columns: label name, label class, label volume.
    """
    df = pd.read_csv(file_path)
    df.columns = ['label', 'label_class', 'volume']
    df = df[['label', 'volume']].dropna()
    volume_series = pd.Series(df['volume'].values, index=df['label'].values)
    return volume_series 