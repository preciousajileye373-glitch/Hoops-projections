import json
from datetime import datetime, timezone
import joblib
import numpy as np
import pandas as pd
import requests

BUNDLE_PATH = "euroleague_pro_bundle.joblib"
MASTER_CSV_PATH = "multi_league_1h_ft_master.csv"
OUTPUT_JSON_PATH = "projections.json"

# Fallback slate used only if live fixture feed returns no upcoming games
FALLBACK_SLATE = [
    {"league": "EUROLEAGUE", "home": "ANADOLU EFES", "away": "VALENCIA BASKET", "line_1h": 82.5},
    {"league": "EUROLEAGUE", "home": "FENERBAHCE", "away": "CRVENA ZVEZDA", "line_1h": 82.5},
    {"league": "EUROLEAGUE", "home": "HAPOEL TEL AVIV", "away": "OLIMPIA MILANO", "line_1h": 82.5},
    {"league": "EUROLEAGUE", "home": "BAYERN MUNICH", "away": "PARIS BASKETBALL", "line_1h": 82.5},
    {"league": "EUROLEAGUE", "home": "REAL MADRID", "away": "BARCELONA", "line_1h": 82.5},
]



def load_bundle_and_history():
    bundle = joblib.load(BUNDLE_PATH)
    model = bundle.get("model")
    features = bundle.get(
        "features",
        ["h_l5_pts", "a_l5_pts", "h_l5_allowed", "a_l5_allowed", "avg_l5_pace"],
    )
    teams = bundle.get("teams", [])

    # Support both v2 team_history and pro bundle hist structures
    raw_hist = bundle.get("team_history") or bundle.get("hist") or {}
    normalized_hist = {}

    for key, entries in raw_hist.items():
        if isinstance(key, tuple) and len(key) == 2:
            _, team_name = key
        else:
            team_name = str(key)
        t_key = team_name.upper().strip()
        cleaned = []
        for item in entries or []:
            pts = item.get("pts", item.get("p1"))
            allowed = item.get("all", item.get("a1"))
            pace = item.get("pace", 74.0)
            if pts is not None and allowed is not None:
                cleaned.append({
                    "pts": float(pts),
                    "all": float(allowed),
                    "pace": float(pace),
                })
        if cleaned:
            normalized_hist.setdefault(t_key, []).extend(cleaned)

    # Also supplement from multi_league_1h_ft_master.csv if available
    try:
        df = pd.read_csv(MASTER_CSV_PATH)
        for _, r in df.iterrows():
            h = str(r.get("home_team", "")).upper().strip()
            a = str(r.get("away_team", "")).upper().strip()
            h_1h = r.get("h_1h", r.get("home_1h"))
            a_1h = r.get("a_1h", r.get("away_1h"))
            pace = r.get("est_pace", 74.0)
            if h and a and pd.notna(h_1h) and pd.notna(a_1h):
                normalized_hist.setdefault(h, []).append({
                    "pts": float(h_1h),
                    "all": float(a_1h),
                    "pace": float(pace) if pd.notna(pace) else 74.0,
                })
                normalized_hist.setdefault(a, []).append({
                    "pts": float(a_1h),
                    "all": float(h_1h),
                    "pace": float(pace) if pd.notna(pace) else 74.0,
                })
                if h not in teams:
                    teams.append(h)
                if a not in teams:
                    teams.append(a)
    except Exception as exc:
        print(f"Warning reading {MASTER_CSV_PATH}: {exc}")

    teams = sorted({str(t).upper().strip() for t in teams if str(t).strip()})
    return model, features, normalized_hist, teams
def fetch_upcoming_euroleague_games(seasoncode="E2026"):
        """Attempt to pull upcoming unplayed Euroleague fixtures from public schedule feed."""
        urls = [
            f"https://api-live.euroleague.net/v2/competitions/E/seasons/{seasoncode}/games",
            f"https://api-live.euroleague.net/v2/games?seasonCode={seasoncode}",
        ]

        for url in urls:
            try:
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "application/json, text/plain, */*",
                    "Accept-Language": "en-US,en;q=0.9",
                }
                resp = requests.get(url, headers=headers, timeout=12)
                print("DEBUG_REQ:", url, resp.status_code)

                if resp.status_code != 200:
                    continue

                try:
                    payload = resp.json()
                except ValueError:
                    print("DEBUG_RAW_PREFIX:", repr(resp.text.strip()[:200]))
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(resp.text.strip())
                    payload = [{child.tag: child.text for child in elem} for elem in root]

                games_list = payload if isinstance(payload, list) else payload.get("data") or payload.get("games") or []
                print("DEBUG_GAME_KEYS:", list(games_list[0].keys()) if games_list and isinstance(games_list[0], dict) else type(games_list))
                print("DEBUG_URL_STATUS:", url, resp.status_code, "COUNT:", len(games_list) if isinstance(games_list, list) else 0)
                print("DEBUG_GAMES_LIST_TYPE:", type(games_list), "LEN:", len(games_list) if isinstance(games_list, (list, dict, str)) else "N/A")
                if games_list: print("DEBUG_FIRST_GAME:", games_list[0].get("played"), games_list[0].get("status"), games_list[0].get("local"), games_list[0].get("road"))
                    
                

                upcoming = []
                home_name = ""
                away_name = ""
    
                h_obj = {}
                a_obj = {}
                print("DEBUG_UNPLAYED_COUNT:", sum(1 for x in games_list if isinstance(x, dict) and not x.get("played")))
                first_unplayed = next((x for x in games_list if isinstance(x, dict) and not x.get("played")), None)
                print("DEBUG_FIRST_UNPLAYED:", first_unplayed)
            
                

                  

                for g in games_list:
                    if not isinstance(g, dict):
                        continue
                        print("DEBUG_GAME_SAMPLE:", g.get("played"), g.get("isPlayed"), g.get("status"), g.get("local"), g.get("road"))
                    played = g.get("played")
                    home_score = g.get("homeScore")
                    away_score = g.get("awayScore")
                    is_played = g.get("isPlayed")
                    status = str(g.get("status") or "").lower()
                    if (
                        played is True
                        or is_played is True
                        or status in {"played", "finished", "final", "closed"}
                        or (home_score is not None and away_score is not None and (home_score or away_score))
                    ):
                        print("DEBUG_SKIP:", played, is_played, status, home_score, away_score, g.get("date"))
                        if not played:
                            print("DEBUG_UNPLAYED_SKIP:", g.get("gameCode"), status, home_score, away_score, g.get("date"))
                    
                        
                        continue
                        h_obj = g.get("local") or g.get("homeTeam") or g.get("home") or {}
                        a_obj = g.get("road") or g.get("awayTeam") or g.get("away") or {}
                        h_club = h_obj.get("club") if isinstance(h_obj, dict) and isinstance(h_obj.get("club"), dict) else {}
                        a_club = a_obj.get("club") if isinstance(a_obj, dict) and isinstance(a_obj.get("club"), dict) else {}
                        home_name = (
         h_club.get("name") or h_club.get("abbreviatedName") or h_club.get("code")
         or (h_obj.get("name") or h_obj.get("clubName") or h_obj.get("code") if isinstance(h_obj, dict) else h_obj)
     )
                        away_name = (
         a_club.get("name") or a_club.get("abbreviatedName") or a_club.get("code")
         or (a_obj.get("name") or a_obj.get("clubName") or a_obj.get("code") if isinstance(a_obj, dict) else a_obj)
     )

                    if not played:
                        print("DEBUG_UNPLAYED_NAMES:", repr(home_name), repr(away_name))
                        

                    if not home_name or not away_name:
                        continue
                    tipoff = g.get("date") or g.get("startDate") or g.get("utcDate") or ""
                    if not played:
                        print("DEBUG_UNPLAYED_REACHED_END:", g.get("gameCode"), home_name, away_name)
                    
                    upcoming.append({
                        "league": "EUROLEAGUE",
                        "home": str(home_name).strip(),
                        "away": str(away_name).strip(),
                        "tipoff_utc": str(tipoff),
                        "line_1h": 82.5,
                    })
                    
                print("DEBUG_UPCOMING_LEN:", len(upcoming))
                
                if upcoming:
                    return upcoming
            except Exception as exc:
                print("DEBUG_FETCH_ERR:", url, exc)

        return []
                


def match_team_name(query_name, known_teams, hist):
    q = query_name.upper().strip()
    candidates = sorted(set(known_teams) | set(hist.keys()))
    exact = [t for t in candidates if t == q]
    if exact:
        return exact[0]
    contains = [t for t in candidates if q in t or t in q]
    return contains[0] if contains else q


def compute_l5_features(team_name, hist):
    recent = hist.get(team_name, [])[-5:]
    if not recent:
        return 40.0, 40.0, 74.0
    pts = float(np.mean([x["pts"] for x in recent]))
    allowed = float(np.mean([x["all"] for x in recent]))
    pace = float(np.mean([x["pace"] for x in recent]))
    return pts, allowed, pace


def build_projections():
    model, features, hist, teams = load_bundle_and_history()
    slate = fetch_upcoming_euroleague_games()
    cards = []

    for idx, game in enumerate(slate, start=1):
        league = game.get("league", "EUROLEAGUE").upper().strip()
        h_matched = match_team_name(game["home"], teams, hist)
        a_matched = match_team_name(game["away"], teams, hist)

        h_pts, h_all, h_pac = compute_l5_features(h_matched, hist)
        a_pts, a_all, a_pac = compute_l5_features(a_matched, hist)

        feature_row = pd.DataFrame([{
            "h_l5_pts": h_pts,
            "a_l5_pts": a_pts,
            "h_l5_allowed": h_all,
            "a_l5_allowed": a_all,
            "avg_l5_pace": 0.5 * (h_pac + a_pac),
        }])

        if model is not None:
            ordered_cols = [c for c in features if c in feature_row.columns]
            pred_1h = float(model.predict(feature_row[ordered_cols])[0])
        else:
            pred_1h = float(round(0.5 * ((h_pts + a_all) + (a_pts + h_all)), 1))

        line_1h = float(game.get("line_1h", 82.5))
        edge_1h = round(pred_1h - line_1h, 1)

        if abs(edge_1h) >= 3.0:
            signal = f"STRONG {'OVER' if edge_1h > 0 else 'UNDER'}"
            confidence = "HIGH"
        elif abs(edge_1h) >= 1.5:
            signal = f"LEAN {'OVER' if edge_1h > 0 else 'UNDER'}"
            confidence = "MEDIUM"
        else:
            signal = "PASS"
            confidence = "LOW"
        ft_home = round(h_pts + a_all, 1)
        ft_away = round(a_pts + h_all, 1)
        ft_total = round(ft_home + ft_away, 1)

        if signal == "PASS":
            ft_lean = "PASS"
            pick = f"No bet ({h_matched} vs {a_matched})"
        else:
            ft_lean = "OVER" if "OVER" in signal else "UNDER"
            pick = f"1H {signal} ({round(line_1h, 1)})"
            
        cards.append({
            "id": f"{league.lower()}-{idx}-{h_matched[:6]}-{a_matched[:6]}",
            "league": league,
            "home_team": h_matched,
            "away_team": a_matched,
            "matchup": f"{h_matched} vs {a_matched}",
            "tipoff_utc": game.get("tipoff_utc", ""),
            "proj_1h": round(pred_1h, 1),
            "line_1h": round(line_1h, 1),
            "edge_1h": edge_1h,
            "signal": signal,
            "confidence": confidence,
            "ft_total": ft_total,
            "ft_home": ft_home,
            "ft_away": ft_away,
            "ft_lean": ft_lean,
            "pick": pick,
            
        })

    output = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(cards),
        "cards": cards,
    }

    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"Wrote {len(cards)} projection cards to {OUTPUT_JSON_PATH}")


if __name__ == "__main__":
    build_projections()
