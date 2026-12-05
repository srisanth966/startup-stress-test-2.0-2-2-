import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd
import streamlit as st


CATEGORIES = {
    "Restaurants and takeaway": ("amenity", "restaurant|fast_food"),
    "Cafés": ("amenity", "cafe"),
    "Gyms": ("leisure", "fitness_centre"),
}
GEOAPIFY_CATEGORIES = {
    "Restaurants and takeaway": ["catering.restaurant", "catering.fast_food"],
    "Cafés": ["catering.cafe"],
    "Gyms": ["sport.fitness.gym", "sport.fitness.fitness_centre"],
}
DEMO = (
    {"type": "way", "id": 1307421326, "tags": {"name": "North Square", "amenity": "cafe"}},
    {"type": "way", "id": 1307421328, "tags": {"name": "Domino's", "amenity": "fast_food"}},
    {"type": "way", "id": 1428292794, "tags": {"name": "Jarvinia Tea Kadai", "amenity": "cafe"}},
)


def discovery_rows(elements, category):
    field, values = CATEGORIES[category]
    results = {}
    for element in elements:
        tags = element.get("tags", {})
        kind, name = tags.get(field), tags.get("name", "").strip()
        if kind in values.split("|") and name and element.get("type") in {"node", "way", "relation"}:
            source = f"https://www.openstreetmap.org/{element['type']}/{element['id']}"
            results[source] = {"Business": name, "Mapped category": kind.replace("_", " "), "Map source": source}
    return sorted(results.values(), key=lambda row: row["Business"].casefold())


@st.cache_data(ttl=900, max_entries=64, show_spinner=False)
def find_competitors(coordinates, radius, category, provider):
    try:
        latitude, longitude = map(float, coordinates.split(","))
    except ValueError:
        raise ValueError("Enter latitude and longitude separated by a comma.") from None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Enter a valid latitude and longitude.")
    if provider == "Geoapify":
        return geoapify_rows(latitude, longitude, radius, category)
    field, values = CATEGORIES[category]
    query = (f'[out:json][timeout:12];nwr["{field}"~"^({values})$"]["name"]'
             f'(around:{radius},{latitude:.6f},{longitude:.6f});out tags 40;')
    endpoint = os.getenv("STARTUP_OVERPASS_URL") or "https://overpass.private.coffee/api/interpreter"
    request = Request(endpoint + "?" + urlencode({"data": query}),
                      headers={"User-Agent": "StartupStressTest/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=16) as response:
        payload = json.load(response)
    if payload.get("remark"):
        raise ValueError("The map service could not complete the search.")
    return discovery_rows(payload["elements"], category)


def geoapify_rows(latitude, longitude, radius, category):
    body = {
        "categories": GEOAPIFY_CATEGORIES[category],
        "filter": {"type": "circle", "lat": latitude, "lon": longitude, "radius": radius},
        "bias": {"type": "proximity", "lat": latitude, "lon": longitude},
        "limit": 40,
    }
    request = Request("https://api.geoapify.com/v2/places", data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json", "x-api-key": os.environ["GEOAPIFY_API_KEY"]})
    with urlopen(request, timeout=16) as response:
        features = json.load(response)["features"]
    results = {}
    for feature in features:
        place = feature["properties"]
        name = str(place.get("name") or "").strip()
        lat, lon = place.get("lat"), place.get("lon")
        if not name or lat is None or lon is None:
            continue
        source = f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=18/{lat:.6f}/{lon:.6f}"
        results[(name.casefold(), source)] = {
            "Business": name, "Mapped category": category,
            "Address": place.get("formatted", ""), "Map source": source,
        }
    return list(results.values())


def show_competitor_discovery(key, business_type):
    with st.expander("Find competitor leads"):
        st.caption("Search around a public market location. Check each lead’s offer and price before adding it to the evidence table.")
        categories = list(CATEGORIES)
        defaults = {"Cafe": 1, "Gym": 2}
        category = st.selectbox("Mapped business category", categories, index=defaults.get(business_type, 0),
                                key=f"{key}-discovery-category")
        coordinates = st.text_input("Market latitude, longitude", placeholder="12.8406, 80.1534",
                                    key=f"{key}-discovery-coordinates")
        radius = st.selectbox("Search radius (km)", [1, 2, 5], key=f"{key}-discovery-radius")
        providers = ["Geoapify", "OpenStreetMap (Overpass)"] if os.getenv("GEOAPIFY_API_KEY") else ["OpenStreetMap (Overpass)"]
        provider = st.selectbox("Live map provider", providers, key=f"{key}-discovery-provider")
        st.caption(f"Live search sends the public location, radius, and category to {provider}.")
        search = st.button("Search nearby businesses", disabled=not coordinates.strip(), key=f"{key}-discovery-search")
        demo = st.checkbox("Show the offline Kelambakkam map sample", key=f"{key}-discovery-demo")
        result_key = f"{key}-discovery-result"
        signature = (coordinates.strip(), radius, category, provider)
        if search:
            with st.spinner(f"Searching {provider}…"):
                try:
                    results = find_competitors(signature[0], radius * 1000, category, provider)
                    st.session_state[result_key] = (signature, results, "")
                except (OSError, ValueError, KeyError, TypeError) as error:
                    message = str(error) if isinstance(error, ValueError) and not isinstance(error, json.JSONDecodeError) else ""
                    st.session_state[result_key] = (signature, [], message or f"{provider} is unavailable. Try another configured provider or use the offline sample.")
        if demo:
            st.caption("Offline OpenStreetMap sample from Kelambakkam, Chennai, collected 4 December 2026.")
            results = discovery_rows(DEMO, category)
        else:
            previous = st.session_state.get(result_key)
            if not previous or previous[0] != signature:
                return
            _, results, error = previous
            if error:
                st.warning(error)
                return
        if not demo and provider == "Geoapify":
            st.caption("Powered by [Geoapify](https://www.geoapify.com/)")
        st.caption("© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)")
        if results:
            st.dataframe(pd.DataFrame(results), hide_index=True,
                         column_config={"Map source": st.column_config.LinkColumn("Map source")})
        else:
            st.info("No named businesses in this category were found in the selected results.")
