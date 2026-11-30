import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

TICKETMASTER_KEY = os.getenv("TICKETMASTER_API_KEY")
SETLISTFM_KEY = os.getenv("SETLISTFM_API_KEY")
EDMTRAIN_KEY = os.getenv("EDMTRAIN_API_KEY")

DATA_DIR = os.path.join(os.path.dirname(__file__), "../../data/raw")


# ── Ticketmaster ──────────────────────────────────────────────────────────────

def fetch_ticketmaster_events(state_code="CA", genre="Music", size=200):
    """Fetch events from Ticketmaster Discovery API for a given state."""
    url = "https://app.ticketmaster.com/discovery/v2/events.json"
    all_events = []
    page = 0

    while True:
        params = {
            "apikey": TICKETMASTER_KEY,
            "stateCode": state_code,
            "classificationName": genre,
            "size": size,
            "page": page,
            "sort": "date,asc",
        }
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        events = data.get("_embedded", {}).get("events", [])
        if not events:
            break

        for event in events:
            venue = event.get("_embedded", {}).get("venues", [{}])[0]
            classification = event.get("classifications", [{}])[0]
            all_events.append({
                "id": event.get("id"),
                "name": event.get("name"),
                "date": event.get("dates", {}).get("start", {}).get("localDate"),
                "venue_name": venue.get("name"),
                "venue_city": venue.get("city", {}).get("name"),
                "venue_state": venue.get("state", {}).get("stateCode"),
                "venue_lat": venue.get("location", {}).get("latitude"),
                "venue_lon": venue.get("location", {}).get("longitude"),
                "genre": classification.get("genre", {}).get("name"),
                "subgenre": classification.get("subGenre", {}).get("name"),
                "url": event.get("url"),
            })

        total_pages = data.get("page", {}).get("totalPages", 1)
        print(f"Ticketmaster: fetched page {page + 1} of {total_pages}")
        page += 1
        if page >= total_pages:
            break

    return pd.DataFrame(all_events)


# ── Setlist.fm ────────────────────────────────────────────────────────────────

def fetch_setlistfm_concerts(city="Los Angeles", state="California", country_code="US", pages=5):
    """Fetch concert setlists from Setlist.fm for a given city."""
    url = "https://api.setlist.fm/rest/1.0/search/setlists"
    headers = {
        "x-api-key": SETLISTFM_KEY,
        "Accept": "application/json",
    }
    all_setlists = []

    for page in range(1, pages + 1):
        params = {
            "cityName": city,
            "countryCode": country_code,
            "p": page,
        }
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()

        setlists = data.get("setlist", [])
        if not setlists:
            break

        for s in setlists:
            venue = s.get("venue", {})
            artist = s.get("artist", {})
            songs = [song.get("name") for set_ in s.get("sets", {}).get("set", []) for song in set_.get("song", [])]
            all_setlists.append({
                "id": s.get("id"),
                "artist": artist.get("name"),
                "artist_mbid": artist.get("mbid"),
                "venue_name": venue.get("name"),
                "venue_city": venue.get("city", {}).get("name"),
                "venue_state": venue.get("city", {}).get("state"),
                "event_date": s.get("eventDate"),
                "song_count": len(songs),
                "songs": "|".join(songs),
                "tour": s.get("tour", {}).get("name"),
                "url": s.get("url"),
            })

        print(f"Setlist.fm [{city}]: fetched page {page}")

    return pd.DataFrame(all_setlists)


# ── EDM Train ─────────────────────────────────────────────────────────────────

def fetch_edmtrain_events(state="CA"):
    """Fetch EDM events from EDM Train API."""
    url = "https://edmtrain.com/api/events"
    params = {
        "client": EDMTRAIN_KEY,
        "state": state,
    }
    response = requests.get(url, params=params)
    response.raise_for_status()
    data = response.json()

    events = data.get("data", [])
    rows = []
    for event in events:
        venue = event.get("venue", {})
        rows.append({
            "id": event.get("id"),
            "name": event.get("name"),
            "date": event.get("date"),
            "ages": event.get("ages"),
            "ticket_url": event.get("link"),
            "venue_name": venue.get("name"),
            "venue_city": venue.get("location"),
            "venue_state": venue.get("state"),
            "venue_lat": venue.get("latitude"),
            "venue_lon": venue.get("longitude"),
            "artists": ", ".join([a.get("name", "") for a in event.get("artistList", [])]),
        })

    return pd.DataFrame(rows)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    os.makedirs(DATA_DIR, exist_ok=True)

    print("=== Fetching Ticketmaster events (NorCal) ===")
    tm_norcal = fetch_ticketmaster_events(state_code="CA")
    tm_norcal.to_csv(f"{DATA_DIR}/ticketmaster_ca_events.csv", index=False)
    print(f"Saved {len(tm_norcal)} events to ticketmaster_ca_events.csv\n")

    print("=== Fetching Setlist.fm concerts (Los Angeles) ===")
    sl_la = fetch_setlistfm_concerts(city="Los Angeles", pages=5)
    sl_la.to_csv(f"{DATA_DIR}/setlistfm_la_concerts.csv", index=False)
    print(f"Saved {len(sl_la)} setlists to setlistfm_la_concerts.csv\n")

    print("=== Fetching Setlist.fm concerts (San Francisco) ===")
    sl_sf = fetch_setlistfm_concerts(city="San Francisco", pages=5)
    sl_sf.to_csv(f"{DATA_DIR}/setlistfm_sf_concerts.csv", index=False)
    print(f"Saved {len(sl_sf)} setlists to setlistfm_sf_concerts.csv\n")

    print("=== Fetching EDM Train events (CA) ===")
    edm = fetch_edmtrain_events(state="CA")
    edm.to_csv(f"{DATA_DIR}/edmtrain_ca_events.csv", index=False)
    print(f"Saved {len(edm)} events to edmtrain_ca_events.csv\n")

    print("Done! All data saved to data/raw/")


if __name__ == "__main__":
    main()
