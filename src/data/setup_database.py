import pandas as pd
import sqlalchemy
import kagglehub
import os

DATASET = 'kaitoland/music-events-festivals-musicbrainz'
DB_USER = 'root'
DB_PASS = ''
DB_HOST = 'localhost'
DB_NAME = 'ca_music'

def main():
    print('Downloading dataset...')
    path = kagglehub.dataset_download(DATASET)
    print(f'Dataset path: {path}')

    print('Connecting to MySQL...')
    engine = sqlalchemy.create_engine(f'mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}/', echo=False)
    with engine.connect() as conn:
        conn.execute(sqlalchemy.text(f'CREATE DATABASE IF NOT EXISTS {DB_NAME}'))
        print(f'Database `{DB_NAME}` ready')

    engine = sqlalchemy.create_engine(f'mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}/{DB_NAME}', echo=False)

    tables = {
        'events': 'events.csv',
        'places': 'places.csv',
        'event_performers': 'event_performers.csv',
        'event_places': 'event_places.csv',
        'series': 'series.csv',
        'event_series': 'event_series.csv',
    }

    for table_name, filename in tables.items():
        filepath = os.path.join(path, filename)
        if not os.path.exists(filepath):
            print(f'Skipping {filename} (not found)')
            continue
        print(f'Loading {filename} into `{table_name}`...')
        df = pd.read_csv(filepath)
        df.to_sql(table_name, engine, if_exists='replace', index=False, chunksize=1000)
        print(f'  {len(df)} rows loaded')

    print('\nDone! All tables loaded into ca_music database.')
    print('Tables:')
    with engine.connect() as conn:
        result = conn.execute(sqlalchemy.text('SHOW TABLES'))
        for row in result:
            print(f'  {row[0]}')

if __name__ == '__main__':
    main()
