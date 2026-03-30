import json


def move_refs():
    # Load the original JSON data
    with open('output/processed.json', 'r') as file:
        data = json.load(file)

    # Filter items that have 'ssrn.com' in the URL and remove the 'status' field
    ssrn_items = []
    original_items_to_keep = []

    for item in data:
        if 'ssrn.com' in item.get('url', ''):
            # Remove 'status' field
            item.pop('status', None)
            ssrn_items.append(item)
        else:
            original_items_to_keep.append(item)

    # Save the filtered items to a new JSON file
    with open('output/ssrn_reprocessing.json', 'w') as file:
        json.dump(ssrn_items, file, indent=2)

    # Save the remaining items back to the original JSON file
    with open('output/processed.json', 'w') as file:
        json.dump(original_items_to_keep, file, indent=2)

    print(f"Moved {len(ssrn_items)} items to 'ssrn_reprocessing.json' and updated 'processed.json'.")


if __name__ == "__main__":
    move_refs()
