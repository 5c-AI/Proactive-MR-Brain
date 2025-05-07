import sys
from utils.pipeline import process_study

def main():
    # Example usage
    if len(sys.argv) > 1:
        study_id = sys.argv[1]
    else:
        study_id = input("Enter study_id: ")
    result = process_study(study_id)
    print("Result:", result)

if __name__ == "__main__":
    main() 