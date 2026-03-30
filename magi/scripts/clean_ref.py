import json


def clean_refs():
    # Load the JSON data from a file
    input_file = 'output/processed.json'  # Replace with your actual file path
    filtered_file = 'output/processed2.json'  # The file where filtered data will be saved
    mismatch_file = 'output/mismatch.json'  # The file where 'title mismatch' items will be saved

    # Read the content of the JSON file
    with open(input_file, 'r') as f:
        data = json.load(f)

    # Filter out items with 'title mismatch' and move them to a separate list
    filtered_data = [item for item in data if item['status'] != 'title mismatch']
    mismatch_data = [item for item in data if item['status'] == 'title mismatch']

    # Save the filtered data back to the filtered JSON file
    with open(filtered_file, 'w') as f:
        json.dump(filtered_data, f, indent=4)

    # Save the 'title mismatch' items to a separate JSON file
    with open(mismatch_file, 'w') as f:
        json.dump(mismatch_data, f, indent=4)

    print(f"Filtered data saved to {filtered_file}")
    print(f"Title mismatch items saved to {mismatch_file}")


if __name__ == "__main__":
    clean_refs()
