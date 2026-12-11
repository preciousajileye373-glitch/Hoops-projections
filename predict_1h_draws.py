import json
import math
import pandas as pd

# 2026/27 Top 5 European Leagues (Free CSVs with Half-Time scores)
LEAGUES = {
    "Premier League": "https://www.football-data.co.uk/mmz4281/2627/E0.csv",
    "La Liga": "https://www.football-data.co.uk/mmz4281/2627/SP1.csv",
    "Serie A": "https://www.football-data.co.uk/mmz4281/2627/I1.csv",
    "Bundesliga": "https://www.football-data.co.uk/mmz4281/2627/D1.csv",
    "Ligue 1": "https://www.football-data.co.uk/mmz4281/2627/F1.csv",
}

def poisson_prob(k, lam):
    """Calculates Poisson probability of k goals given expected goals lam."""
    return (lam ** k) * math.exp(-lam) / math.factorial(k)

def calculate_1h_draw_prob(home_1h_xg, away_1h_xg, rho=-0.12):
    """
    Calculates First-Half Draw probability (0-0, 1-1, 2-2, 3-3)
    with a Dixon-Coles low-score adjustment (rho) for 0-0 and 1-1.
    """
    prob_draw = 0.0
    for goals in range(4):
        p = poisson_prob(goals, home_1h_xg) * poisson_prob(goals, away_1h_xg)
        if goals == 0:
            p *= (1 - home_1h_xg * away_1h_xg * rho)
        elif goals == 1:
            p *= (1 - rho)
        prob_draw += p
    return round(prob_draw * 100, 1)

def run_model():
    all_team_stats = {}

    for league_name, url in LEAGUES.items():
        df = pd.read_csv(url)
        # Keep only completed matches that have half-time scores
        df = df.dropna(subset=["HomeTeam", "AwayTeam", "HTHG", "HTAG"])

        avg_home_1h = df["HTHG"].mean()
        avg_away_1h = df["HTAG"].mean()

        teams = set(df["HomeTeam"]).union(set(df["AwayTeam"]))
        for team in teams:
            home_games = df[df["HomeTeam"] == team]
            away_games = df[df["AwayTeam"] == team]

            home_att = (home_games["HTHG"].mean() / avg_home_1h) if len(home_games) > 0 else 1.0
            home_def = (home_games["HTAG"].mean() / avg_away_1h) if len(home_games) > 0 else 1.0
            away_att = (away_games["HTAG"].mean() / avg_away_1h) if len(away_games) > 0 else 1.0
            away_def = (away_games["HTHG"].mean() / avg_home_1h) if len(away_games) > 0 else 1.0

            all_team_stats[team] = {
                "league": league_name,
                "avg_home_1h": round(avg_home_1h, 3),
                "avg_away_1h": round(avg_away_1h, 3),
                "home_att_1h": round(home_att, 3),
                "home_def_1h": round(home_def, 3),
                "away_att_1h": round(away_att, 3),
                "away_def_1h": round(away_def, 3),
            }

    # Example test matchup using calculated 1H ratings
    sample_home = "Arsenal"
    sample_away = "Chelsea"
    if sample_home in all_team_stats and sample_away in all_team_stats:
        h = all_team_stats[sample_home]
        a = all_team_stats[sample_away]
        exp_home_1h = h["home_att_1h"] * a["away_def_1h"] * h["avg_home_1h"]
        exp_away_1h = a["away_att_1h"] * h["home_def_1h"] * h["avg_away_1h"]
        draw_prob = calculate_1h_draw_prob(exp_home_1h, exp_away_1h)
        print(f"{sample_home} vs {sample_away} -> 1H Draw Probability: {draw_prob}%")

    with open("team_1h_ratings.json", "w") as f:
        json.dump(all_team_stats, f, indent=2)
    print(f"Saved 1H ratings for {len(all_team_stats)} teams.")

if __name__ == "__main__":
    run_model()
                         
