import json
import math
import os
import pandas as pd

LEAGUES = {
    "Premier League": "https://www.football-data.co.uk/mmz4281/2627/E0.csv",
    "La Liga": "https://www.football-data.co.uk/mmz4281/2627/SP1.csv",
    "Serie A": "https://www.football-data.co.uk/mmz4281/2627/I1.csv",
    "Bundesliga": "https://www.football-data.co.uk/mmz4281/2627/D1.csv",
    "Ligue 1": "https://www.football-data.co.uk/mmz4281/2627/F1.csv",
}

# Slight 1H baseline adjustments by competition
COMPETITION_FACTORS = {
    "Premier League": 1.00,
    "La Liga": 1.00,
    "Serie A": 1.00,
    "Bundesliga": 1.00,
    "Ligue 1": 1.00,
    "Champions League": 0.96,
    "Europa League": 0.98,
    "Conference League": 0.99,
}

# Common name variations between fixture lists and CSVs
TEAM_ALIASES = {
    "Brighton and Hove Albion": "Brighton",
    "Brighton & Hove Albion": "Brighton",
    "SC Freiburg": "Freiburg",
    "AS Monaco": "Monaco",
    "Atalanta BC": "Atalanta",
}


def normalize_team(name):
    return TEAM_ALIASES.get(name.strip(), name.strip())


def poisson_prob(k, lam):
    return (lam ** k) * math.exp(-lam) / math.factorial(k)


def calculate_1h_draw_prob(home_1h_xg, away_1h_xg, rho=-0.12):
    prob_draw = 0.0
    for goals in range(4):
        p = poisson_prob(goals, home_1h_xg) * poisson_prob(goals, away_1h_xg)
        if goals == 0:
            p *= (1 - home_1h_xg * away_1h_xg * rho)
        elif goals == 1:
            p *= (1 - rho)
        prob_draw += p
    return round(prob_draw * 100, 1)


def build_ratings():
    team_stats = {}
    league_averages = {}

    for league_name, url in LEAGUES.items():
        df = pd.read_csv(url)
        df = df.dropna(subset=["HomeTeam", "AwayTeam", "HTHG", "HTAG"])

        avg_home_1h = float(df["HTHG"].mean())
        avg_away_1h = float(df["HTAG"].mean())
        league_averages[league_name] = {
            "avg_home_1h": avg_home_1h,
            "avg_away_1h": avg_away_1h,
        }

        teams = set(df["HomeTeam"]).union(set(df["AwayTeam"]))
        for team in teams:
            clean_name = normalize_team(team)
            home_games = df[df["HomeTeam"] == team]
            away_games = df[df["AwayTeam"] == team]

            home_att = float(home_games["HTHG"].mean() / avg_home_1h) if len(home_games) > 0 else 1.0
            home_def = float(home_games["HTAG"].mean() / avg_away_1h) if len(home_games) > 0 else 1.0
            away_att = float(away_games["HTAG"].mean() / avg_away_1h) if len(away_games) > 0 else 1.0
            away_def = float(away_games["HTHG"].mean() / avg_home_1h) if len(away_games) > 0 else 1.0

            team_stats[clean_name] = {
                "league": league_name,
                "home_att_1h": round(home_att, 3),
                "home_def_1h": round(home_def, 3),
                "away_att_1h": round(away_att, 3),
                "away_def_1h": round(away_def, 3),
            }

    overall_home_1h = sum(v["avg_home_1h"] for v in league_averages.values()) / len(league_averages)
    overall_away_1h = sum(v["avg_away_1h"] for v in league_averages.values()) / len(league_averages)

    return team_stats, overall_home_1h, overall_away_1h


def predict_fixtures(team_stats, base_home_1h, base_away_1h):
    if not os.path.exists("fixtures.json"):
        print("No fixtures.json found yet; skipping match projections.")
        return []

    with open("fixtures.json", "r") as f:
        fixtures = json.load(f)

    projections = []
    for game in fixtures:
        comp = game.get("competition", "Premier League")
        comp_factor = COMPETITION_FACTORS.get(comp, 1.0)
        home = normalize_team(game["home"])
        away = normalize_team(game["away"])

        h_stats = team_stats.get(home, {
            "home_att_1h": 1.0,
            "home_def_1h": 1.0,
            "away_att_1h": 1.0,
            "away_def_1h": 1.0,
        })
        a_stats = team_stats.get(away, {
            "home_att_1h": 1.0,
            "home_def_1h": 1.0,
            "away_att_1h": 1.0,
            "away_def_1h": 1.0,
        })

        exp_home_1h = h_stats["home_att_1h"] * a_stats["away_def_1h"] * base_home_1h * comp_factor
        exp_away_1h = a_stats["away_att_1h"] * h_stats["home_def_1h"] * base_away_1h * comp_factor
        draw_prob = calculate_1h_draw_prob(exp_home_1h, exp_away_1h)

        projections.append({
            "competition": comp,
            "date": game.get("date", ""),
            "home": game["home"],
            "away": game["away"],
            "exp_1h_home_goals": round(exp_home_1h, 2),
            "exp_1h_away_goals": round(exp_away_1h, 2),
            "ht_draw_prob": draw_prob,
        })

    return projections


def run_model():
    team_stats, base_home_1h, base_away_1h = build_ratings()

    with open("team_1h_ratings.json", "w") as f:
        json.dump(team_stats, f, indent=2)

    projections = predict_fixtures(team_stats, base_home_1h, base_away_1h)
    with open("football_1h_projections.json", "w") as f:
        json.dump(projections, f, indent=2)

    print(f"Saved {len(team_stats)} team ratings and {len(projections)} fixture projections.")


if __name__ == "__main__":
    run_model()
    
