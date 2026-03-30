import json
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.future import select
from models import Reference, Base
from config import POSTGRES_CONNECTION  # Adjust your config file accordingly

# Create an asynchronous engine and session factory
engine = create_async_engine(POSTGRES_CONNECTION, echo=True, future=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

# Function to migrate data from JSON file to PostgreSQL
async def migrate_data_to_db(json_file_path):
    # Read the data from the JSON file
    with open(json_file_path, 'r') as file:
        data = json.load(file)

    # Create a new session to interact with the database
    async with SessionLocal() as session:
        # Loop through the items in the JSON and add them to the database
        for item in data:
            # Explicitly cast year to integer and other fields if necessary
            if item['year'] is not None and not item['year'].isdigit():
                continue

            if 'url' not in item:
                continue

            year = None
            if item['year'] is not None:
                year = int(item['year'])

            # Check if the item already exists in the database by comparing all fields
            result = await session.execute(
                select(Reference).filter(
                    Reference.title == item['title'],
                    Reference.authors == item['authors'],
                    Reference.year == year,
                    Reference.citation == item['citation'],
                    Reference.url == item['url']
                )
            )
            existing_reference = result.scalar()

            # If the reference doesn't exist (i.e., no match for all fields), add it
            if not existing_reference:
                if 'status' not in item:
                    status = None
                else:
                    status = item['status']

                new_reference = Reference(
                    title=item['title'],
                    authors=item['authors'],
                    year=year,
                    citation=item['citation'],
                    url=item['url'],
                    status=status,
                )
                session.add(new_reference)

        # Commit the session to persist changes
        await session.commit()

# Main function to run the migration
async def main():
    json_file_path = 'output/references.json'  # Path to your JSON file
    await migrate_data_to_db(json_file_path)

if __name__ == "__main__":
    # Run the migration
    import asyncio
    asyncio.run(main())
