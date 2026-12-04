import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sqlalchemy
import os
from itertools import combinations
import networkx as nx

st.set_page_config(page_title='CA Music Festival Analysis', layout='wide')
st.title('California Music Festival Analysis')
st.markdown('### Brent Young & Sam Hubler')

# ── Data Loading ──────────────────────────────────────────────────────────────

@st.cache_data
def load_data():
    USE_DATABASE = os.getenv('USE_DATABASE', 'false').lower() == 'true'

    if USE_DATABASE:
        engine = sqlalchemy.create_engine(
            f"mysql+pymysql://{os.getenv('DB_USER','root')}:{os.getenv('DB_PASS','')}@{os.getenv('DB_HOST','localhost')}/{os.getenv('DB_NAME','ca_music')}"
        )
        events = pd.read_sql('SELECT * FROM events', engine)
        places = pd.read_sql('SELECT * FROM places', engine)
        performers = pd.read_sql('SELECT * FROM event_performers', engine)
    else:
        import kagglehub
        path = kagglehub.dataset_download('kaitoland/music-events-festivals-musicbrainz')
        events = pd.read_csv(f'{path}/events.csv')
        places = pd.read_csv(f'{path}/places.csv')
        performers = pd.read_csv(f'{path}/event_performers.csv')

    df = events.merge(places, on='place_id', how='left', suffixes=('_event', '_place'))
    df['date'] = pd.to_datetime(df['begin_date'], errors='coerce')
    df['year'] = df['date'].dt.year

    # US-wide data
    us = df[df['country_code_place'] == 'US'].dropna(subset=['date']).copy()

    #Masking for location data in California
    CA_BOUNDARY = [
        (-124.48, 42.00), (-120.00, 42.00), (-120.00, 39.00),
        (-119.50, 38.70), (-119.00, 38.00), (-118.50, 37.00),
        (-117.70, 35.50), (-117.10, 35.00), (-114.70, 35.00),
        (-114.70, 32.70), (-117.20, 32.50), (-118.00, 33.00),
        (-118.70, 33.50), (-119.50, 34.00), (-120.50, 34.50),
        (-121.30, 35.00), (-121.80, 35.80), (-122.40, 36.50),
        (-122.90, 37.20), (-123.30, 38.00), (-123.80, 39.00),
        (-124.40, 40.00)
    ]

    def inside_polygon(lon, lat, polygon):
        inside = False
        for i in range(len(polygon)):
            x1, y1 = polygon[i]
            x2, y2 = polygon[(i + 1) % len(polygon)]
            crosses = (y1 > lat) != (y2 > lat)
            if crosses and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                inside = not inside
        return inside

    ca_mask = us.apply(lambda row: inside_polygon(row['longitude'], row['latitude'], CA_BOUNDARY), axis=1)
    ca = us[ca_mask].copy()
    ca['region'] = ca['latitude'].apply(lambda x: 'SoCal' if x < 35.5 else 'NorCal')
    print(f'California events: {len(ca):,}')
    print(ca['region'].value_counts())

    """
    # California only
    ca = us[(us['latitude'] >= 32.5) & (us['latitude'] <= 42.0) &
            (us['longitude'] >= -124.5) & (us['longitude'] <= -114.0)].copy()
    ca['region'] = ca['latitude'].apply(lambda x: 'SoCal' if x < 35.5 else 'NorCal')"""

    return ca, us, performers

with st.spinner('Loading data...'):
    ca, us, performers = load_data()

# ── Sidebar Filters ───────────────────────────────────────────────────────────

st.sidebar.header('Filters')

region_filter = st.sidebar.multiselect(
    'Region',
    options=['NorCal', 'SoCal'],
    default=['NorCal', 'SoCal']
)

year_min, year_max = int(ca['year'].min()), int(ca['year'].max())
year_range = st.sidebar.slider('Year Range', year_min, year_max, (2000, year_max))

event_types = ca['event_type'].dropna().unique().tolist()
type_filter = st.sidebar.multiselect(
    'Event Type',
    options=event_types,
    default=['Concert', 'Festival']
)

artist_search = st.sidebar.text_input('Search Artist', '')

# ── Apply Filters ─────────────────────────────────────────────────────────────

filtered = ca[
    (ca['region'].isin(region_filter)) &
    (ca['year'] >= year_range[0]) &
    (ca['year'] <= year_range[1]) &
    (ca['event_type'].isin(type_filter))
].copy()

if artist_search:
    ca_perf = filtered[['event_id', 'region']].merge(performers, on='event_id', how='inner')
    matching_events = ca_perf[ca_perf['artist_name'].str.contains(artist_search, case=False, na=False)]['event_id']
    filtered = filtered[filtered['event_id'].isin(matching_events)]

st.sidebar.markdown(f'**{len(filtered):,} events shown**')

COLOR_MAP = {'NorCal': '#1f77b4', 'SoCal': '#ff7f0e'}

# ── Tabs ──────────────────────────────────────────────────────────────────────

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(['Overview', 'Venues', 'Artists', 'Map', 'Network', 'US Overview'])

with tab1:
    st.subheader('NorCal vs SoCal — Total Events')
    region_counts = filtered['region'].value_counts().reset_index()
    region_counts.columns = ['region', 'event_count']
    fig = px.bar(region_counts, x='region', y='event_count', color='region',
                 color_discrete_map=COLOR_MAP,
                 labels={'event_count': 'Number of Events', 'region': 'Region'})
    st.plotly_chart(fig, use_container_width=True)

    st.subheader('Event Trends Over Time')
    trends = filtered.groupby(['year', 'region']).size().reset_index(name='event_count')
    fig = px.line(trends, x='year', y='event_count', color='region',
                  color_discrete_map=COLOR_MAP, markers=True,
                  labels={'event_count': 'Number of Events', 'year': 'Year'})
    st.plotly_chart(fig, use_container_width=True)

    st.subheader('Event Type Mix')
    genre_mix = filtered.groupby(['region', 'event_type']).size().reset_index(name='count')
    fig = px.bar(genre_mix, x='region', y='count', color='event_type', barmode='group',
                 labels={'count': 'Number of Events', 'region': 'Region', 'event_type': 'Event Type'})
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.subheader('Most Active Venues by Region')
    for region in region_filter:
        top_venues = (
            filtered[filtered['region'] == region]['name_place']
            .value_counts().head(10).reset_index()
        )
        top_venues.columns = ['venue', 'event_count']
        fig = px.bar(top_venues, x='event_count', y='venue', orientation='h',
                     title=f'Top 10 Venues — {region}',
                     labels={'event_count': 'Number of Events', 'venue': 'Venue'})
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)

with tab3:
    st.subheader('Most-Booked Artists by Region')
    ca_performers = filtered[['event_id', 'region']].merge(performers, on='event_id', how='inner')
    for region in region_filter:
        top_artists = (
            ca_performers[ca_performers['region'] == region]['artist_name']
            .value_counts().head(10).reset_index()
        )
        top_artists.columns = ['artist', 'appearances']
        fig = px.bar(top_artists, x='appearances', y='artist', orientation='h',
                     title=f'Top 10 Artists — {region}',
                     labels={'appearances': 'Appearances', 'artist': 'Artist'})
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)

    st.subheader('Artist Popularity Over Time')
    ca_perf_time = filtered[['event_id', 'year']].merge(performers, on='event_id', how='inner')
    top_10 = ca_perf_time['artist_name'].value_counts().head(10).index.tolist()
    artist_trends = (
        ca_perf_time[ca_perf_time['artist_name'].isin(top_10)]
        .groupby(['year', 'artist_name']).size().reset_index(name='appearances')
    )
    fig = px.line(artist_trends, x='year', y='appearances', color='artist_name',
                  markers=True, labels={'appearances': 'Appearances', 'year': 'Year', 'artist_name': 'Artist'})
    st.plotly_chart(fig, use_container_width=True)

with tab4:
    st.subheader('Interactive Map of Venues')
    map_df = filtered.dropna(subset=['latitude', 'longitude']).copy()
    venue_counts = map_df.groupby(['name_place', 'latitude', 'longitude', 'region', 'area_name_place']).size().reset_index(name='event_count')
    fig = px.scatter_map(
        venue_counts, lat='latitude', lon='longitude',
        hover_name='name_place',
        hover_data={'area_name_place': True, 'event_count': True, 'latitude': False, 'longitude': False},
        color='region', size='event_count', size_max=20,
        zoom=5, center={'lat': 36.7, 'lon': -119.4},
        color_discrete_map=COLOR_MAP
    )
    fig.update_layout(map_style='open-street-map', height=600)
    st.plotly_chart(fig, use_container_width=True)

with tab5:
    st.subheader('Artist Co-Lineup Network (CA Festivals)')
    ca_festivals = filtered[filtered['event_type'] == 'Festival'][['event_id']]
    festival_performers = ca_festivals.merge(performers, on='event_id', how='inner')
    festival_sizes = festival_performers.groupby('event_id')['artist_name'].count()
    valid = festival_sizes[(festival_sizes >= 2) & (festival_sizes <= 15)].index
    festival_performers = festival_performers[festival_performers['event_id'].isin(valid)]

    G = nx.Graph()
    for event_id, group in festival_performers.groupby('event_id'):
        artists = group['artist_name'].tolist()
        for a1, a2 in combinations(artists, 2):
            if G.has_edge(a1, a2):
                G[a1][a2]['weight'] += 1
            else:
                G.add_edge(a1, a2, weight=1)

    edges_to_keep = [(u, v) for u, v, d in G.edges(data=True) if d['weight'] >= 3]
    if edges_to_keep:
        G = G.edge_subgraph(edges_to_keep).copy()
        top_nodes = [n for n, _ in sorted(G.degree, key=lambda x: x[1], reverse=True)[:25]]
        G = G.subgraph(top_nodes).copy()
        pos = nx.kamada_kawai_layout(G)

        edge_x, edge_y = [], []
        for u, v in G.edges():
            x0, y0 = pos[u]; x1, y1 = pos[v]
            edge_x += [x0, x1, None]; edge_y += [y0, y1, None]

        node_degree = [G.degree(n) for n in G.nodes()]
        fig = go.Figure(
            data=[
                go.Scatter(x=edge_x, y=edge_y, mode='lines', line=dict(width=1, color='#aaa'), hoverinfo='none'),
                go.Scatter(x=[pos[n][0] for n in G.nodes()], y=[pos[n][1] for n in G.nodes()],
                           mode='markers+text', text=list(G.nodes()), textposition='top center',
                           textfont=dict(size=9), hoverinfo='text',
                           marker=dict(size=[8 + d * 3 for d in node_degree], color=node_degree,
                                       colorscale='Viridis', showscale=True))
            ],
            layout=go.Layout(showlegend=False, hovermode='closest', height=650,
                             xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                             yaxis=dict(showgrid=False, zeroline=False, showticklabels=False))
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info('Not enough data for network graph with current filters.')

with tab6:
    st.subheader('Music Events Across the United States')

    us_filtered = us[
        (us['year'] >= year_range[0]) &
        (us['year'] <= year_range[1]) &
        (us['event_type'].isin(type_filter))
    ].copy()

    # Events by state
    state_counts = us_filtered.groupby('area_name_place').size().reset_index(name='event_count')
    state_counts = state_counts.sort_values('event_count', ascending=False).head(20)
    fig = px.bar(
        state_counts,
        x='area_name_place', y='event_count',
        title='Top 20 Cities by Number of Events (US)',
        labels={'area_name_place': 'City', 'event_count': 'Number of Events'}
    )
    fig.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig, use_container_width=True)

    # US map
    st.subheader('US Venue Map')
    us_map = us_filtered.dropna(subset=['latitude', 'longitude']).copy()
    us_venue_counts = us_map.groupby(['name_place', 'latitude', 'longitude', 'area_name_place']).size().reset_index(name='event_count')
    fig = px.scatter_map(
        us_venue_counts,
        lat='latitude', lon='longitude',
        hover_name='name_place',
        hover_data={'area_name_place': True, 'event_count': True, 'latitude': False, 'longitude': False},
        color='event_count',
        size='event_count',
        size_max=20,
        zoom=3,
        center={'lat': 39.5, 'lon': -98.4},
        title='Music Venues Across the US',
        color_continuous_scale='Viridis'
    )
    fig.update_layout(map_style='open-street-map', height=600)
    st.plotly_chart(fig, use_container_width=True)

    # US event trends over time
    st.subheader('US Event Trends Over Time')
    us_trends = us_filtered[us_filtered['year'] >= 2000].groupby('year').size().reset_index(name='event_count')
    fig = px.line(
        us_trends, x='year', y='event_count',
        markers=True,
        labels={'event_count': 'Number of Events', 'year': 'Year'},
        title='US Music Events Over Time'
    )
    st.plotly_chart(fig, use_container_width=True)
