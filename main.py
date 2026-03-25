# Final Project - Intro to Big Data
# Last.fm dataset analysis
#
# HOW TO RUN:
# 1. make sure mysql is running on your machine
# 2. install requirements: pip install -r requirements.txt
# 3. run: python main.py
#
# all the .dat files need to be in the same folder as this script

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import mysql.connector
import json
import csv

DB_HOST = "127.0.0.1"
DB_USER = "root"
DB_PASS = "root"
DB_NAME = "LastFM"


# ============================================================
# Q1 - Reading and understanding the data
# ============================================================

print("=== Q1: Reading and Understanding the Data ===\n")

# connect to mysql
print("Connecting to MySQL...")
conn = mysql.connector.connect(user=DB_USER, passwd=DB_PASS, host=DB_HOST)
cursor = conn.cursor()

# drop and recreate the database fresh
cursor.execute(f"DROP DATABASE IF EXISTS {DB_NAME}")
cursor.execute(f"CREATE DATABASE {DB_NAME}")
cursor.execute(f"USE {DB_NAME}")
conn.database = DB_NAME
print("Connected to database!\n")

# read all the dat files
# they use tab as separator
print("Reading .dat files...")
artists_df = pd.read_csv("artists.dat", sep="\t")
tags_df = pd.read_csv("tags.dat", sep="\t")
user_artists_df = pd.read_csv("user_artists.dat", sep="\t")
user_friends_df = pd.read_csv("user_friends.dat", sep="\t")
user_taggedartists_df = pd.read_csv("user_taggedartists.dat", sep="\t")
user_taggedartists_ts_df = pd.read_csv("user_taggedartists-timestamps.dat", sep="\t")

print("All files loaded!")
print(f"  artists: {len(artists_df)} rows")
print(f"  tags: {len(tags_df)} rows")
print(f"  user_artists: {len(user_artists_df)} rows")
print(f"  user_friends: {len(user_friends_df)} rows")
print(f"  user_taggedartists: {len(user_taggedartists_df)} rows")
print(f"  user_taggedartists_timestamps: {len(user_taggedartists_ts_df)} rows")

# ---- create the database tables ----
print("\nCreating database tables...")

# drop tables first so we start fresh every time
# need to drop in the right order because of foreign keys
cursor.execute("DROP TABLE IF EXISTS user_pairs_similarity")
cursor.execute("DROP TABLE IF EXISTS neighbors_k_users")
cursor.execute("DROP TABLE IF EXISTS user_taggedartists_timestamps")
cursor.execute("DROP TABLE IF EXISTS user_taggedartists")
cursor.execute("DROP TABLE IF EXISTS user_friends")
cursor.execute("DROP TABLE IF EXISTS user_artists")
cursor.execute("DROP TABLE IF EXISTS artists")
cursor.execute("DROP TABLE IF EXISTS tags")

# artists table
cursor.execute("""
    CREATE TABLE artists (
        id INT NOT NULL,
        name VARCHAR(255) NOT NULL,
        url VARCHAR(500),
        pictureURL VARCHAR(500),
        PRIMARY KEY (id)
    )
""")

# tags table
cursor.execute("""
    CREATE TABLE tags (
        tagID INT NOT NULL,
        tagValue VARCHAR(255) NOT NULL,
        PRIMARY KEY (tagID)
    )
""")

# user_artists - which artists each user listens to and how much
cursor.execute("""
    CREATE TABLE user_artists (
        userID INT NOT NULL,
        artistID INT NOT NULL,
        weight INT NOT NULL,
        PRIMARY KEY (userID, artistID),
        FOREIGN KEY (artistID) REFERENCES artists(id) ON DELETE CASCADE
    )
""")

# user_friends table
cursor.execute("""
    CREATE TABLE user_friends (
        userID INT NOT NULL,
        friendID INT NOT NULL,
        PRIMARY KEY (userID, friendID)
    )
""")

# user_taggedartists
cursor.execute("""
    CREATE TABLE user_taggedartists (
        userID INT NOT NULL,
        artistID INT NOT NULL,
        tagID INT NOT NULL,
        day INT,
        month INT,
        year INT,
        PRIMARY KEY (userID, artistID, tagID),
        FOREIGN KEY (artistID) REFERENCES artists(id) ON DELETE CASCADE,
        FOREIGN KEY (tagID) REFERENCES tags(tagID) ON DELETE CASCADE
    )
""")

# same but with timestamps instead of day/month/year
cursor.execute("""
    CREATE TABLE user_taggedartists_timestamps (
        userID INT NOT NULL,
        artistID INT NOT NULL,
        tagID INT NOT NULL,
        timestamp BIGINT,
        PRIMARY KEY (userID, artistID, tagID),
        FOREIGN KEY (artistID) REFERENCES artists(id) ON DELETE CASCADE,
        FOREIGN KEY (tagID) REFERENCES tags(tagID) ON DELETE CASCADE
    )
""")

conn.commit()
print("Tables created!")

# ---- insert data into tables ----
print("\nInserting data into database...")

# insert artists
artist_data = [
    (int(r["id"]), str(r["name"]), str(r["url"]), str(r["pictureURL"]))
    for _, r in artists_df.iterrows()
]
cursor.executemany("INSERT IGNORE INTO artists VALUES (%s, %s, %s, %s)", artist_data)

# insert tags
tag_data = [(int(r["tagID"]), str(r["tagValue"])) for _, r in tags_df.iterrows()]
cursor.executemany("INSERT IGNORE INTO tags VALUES (%s, %s)", tag_data)

# insert user_artists - only insert rows where artistID is in artists table
valid_artist_ids = set(artists_df["id"].values)
ua_data = [
    (int(r["userID"]), int(r["artistID"]), int(r["weight"]))
    for _, r in user_artists_df.iterrows()
    if int(r["artistID"]) in valid_artist_ids
]
cursor.executemany("INSERT IGNORE INTO user_artists VALUES (%s, %s, %s)", ua_data)

# insert user_friends
uf_data = [(int(r["userID"]), int(r["friendID"])) for _, r in user_friends_df.iterrows()]
cursor.executemany("INSERT IGNORE INTO user_friends VALUES (%s, %s)", uf_data)

# insert user_taggedartists - only where artist and tag exist
valid_tag_ids = set(tags_df["tagID"].values)
uta_data = [
    (int(r["userID"]), int(r["artistID"]), int(r["tagID"]),
     int(r["day"]), int(r["month"]), int(r["year"]))
    for _, r in user_taggedartists_df.iterrows()
    if int(r["artistID"]) in valid_artist_ids and int(r["tagID"]) in valid_tag_ids
]
cursor.executemany("INSERT IGNORE INTO user_taggedartists VALUES (%s, %s, %s, %s, %s, %s)", uta_data)

# insert timestamps version
uts_data = [
    (int(r["userID"]), int(r["artistID"]), int(r["tagID"]), int(r["timestamp"]))
    for _, r in user_taggedartists_ts_df.iterrows()
    if int(r["artistID"]) in valid_artist_ids and int(r["tagID"]) in valid_tag_ids
]
cursor.executemany("INSERT IGNORE INTO user_taggedartists_timestamps VALUES (%s, %s, %s, %s)", uts_data)

conn.commit()
print("Data inserted!")

# ---- describe each dataframe ----
print("\n--- Dataframe Descriptions ---")

all_dfs = {
    "artists": artists_df,
    "tags": tags_df,
    "user_artists": user_artists_df,
    "user_friends": user_friends_df,
    "user_taggedartists": user_taggedartists_df,
    "user_taggedartists_timestamps": user_taggedartists_ts_df,
}

for df_name, df in all_dfs.items():
    print(f"\n=== {df_name} ===")
    print(df.describe())
    print("\nFirst rows:")
    print(df.head())
    print("\nLast rows:")
    print(df.tail())

# ---- plot top 10 artists ----
print("\nCreating top 10 artists plot...")

# sum up the weight for each artist across all users
artist_listen_totals = user_artists_df.groupby("artistID")["weight"].sum()
top10_artist_ids = artist_listen_totals.nlargest(10).index

# get artist names for the ids
top10_names = []
top10_counts = []
for aid in top10_artist_ids:
    row = artists_df[artists_df["id"] == aid]
    if len(row) > 0:
        top10_names.append(row.iloc[0]["name"])
    else:
        top10_names.append(str(aid))
    top10_counts.append(artist_listen_totals[aid])

plt.figure(figsize=(12, 6))
plt.bar(top10_names, top10_counts, color="steelblue")
plt.xlabel("Artist Name")
plt.ylabel("Total Listening Count")
plt.title("Top 10 Artists by Listening Count")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()
plt.savefig("top10_artists.png")
plt.show()
print("Saved top10_artists.png")

# ---- plot top 10 tags ----
print("Creating top 10 tags plot...")

# count how many times each tag appears
tag_usage_counts = user_taggedartists_df.groupby("tagID").size()
top10_tag_ids = tag_usage_counts.nlargest(10).index

top10_tag_names = []
top10_tag_counts = []
for tid in top10_tag_ids:
    row = tags_df[tags_df["tagID"] == tid]
    if len(row) > 0:
        top10_tag_names.append(row.iloc[0]["tagValue"])
    else:
        top10_tag_names.append(str(tid))
    top10_tag_counts.append(tag_usage_counts[tid])

plt.figure(figsize=(12, 6))
plt.bar(top10_tag_names, top10_tag_counts, color="coral")
plt.xlabel("Tag")
plt.ylabel("Count")
plt.title("Top 10 Tags by Usage")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()
plt.savefig("top10_tags.png")
plt.show()
print("Saved top10_tags.png")


# ============================================================
# Q2 - Cleaning the data (remove outliers using z-score)
# ============================================================

print("\n=== Q2: Cleaning the Data ===\n")

# z-score threshold
THRESHOLD = 3

# find outlier artists - based on total listening count
print("Finding artist outliers...")
artist_totals = user_artists_df.groupby("artistID")["weight"].sum()
artist_mean = artist_totals.mean()
artist_std = artist_totals.std()
artist_z = (artist_totals - artist_mean) / artist_std
bad_artists = artist_z[abs(artist_z) > THRESHOLD].index.tolist()
print(f"  Found {len(bad_artists)} outlier artists")

# find outlier tags - based on how many times they are used
print("Finding tag outliers...")
tag_totals = user_taggedartists_df.groupby("tagID").size()
tag_mean = tag_totals.mean()
tag_std = tag_totals.std()
tag_z = (tag_totals - tag_mean) / tag_std
bad_tags = tag_z[abs(tag_z) > THRESHOLD].index.tolist()
print(f"  Found {len(bad_tags)} outlier tags")

# find outlier users - based on total listening count
print("Finding user outliers...")
user_totals = user_artists_df.groupby("userID")["weight"].sum()
user_mean = user_totals.mean()
user_std = user_totals.std()
user_z = (user_totals - user_mean) / user_std
bad_users = user_z[abs(user_z) > THRESHOLD].index.tolist()
print(f"  Found {len(bad_users)} outlier users")

# remove from dataframes
print("\nRemoving outliers from dataframes...")

user_artists_df = user_artists_df[~user_artists_df["artistID"].isin(bad_artists)]
user_artists_df = user_artists_df[~user_artists_df["userID"].isin(bad_users)]
artists_df = artists_df[~artists_df["id"].isin(bad_artists)]

tags_df = tags_df[~tags_df["tagID"].isin(bad_tags)]

user_taggedartists_df = user_taggedartists_df[~user_taggedartists_df["artistID"].isin(bad_artists)]
user_taggedartists_df = user_taggedartists_df[~user_taggedartists_df["tagID"].isin(bad_tags)]
user_taggedartists_df = user_taggedartists_df[~user_taggedartists_df["userID"].isin(bad_users)]

user_friends_df = user_friends_df[~user_friends_df["userID"].isin(bad_users)]

user_taggedartists_ts_df = user_taggedartists_ts_df[~user_taggedartists_ts_df["userID"].isin(bad_users)]
user_taggedartists_ts_df = user_taggedartists_ts_df[~user_taggedartists_ts_df["artistID"].isin(bad_artists)]
user_taggedartists_ts_df = user_taggedartists_ts_df[~user_taggedartists_ts_df["tagID"].isin(bad_tags)]

print("Dataframes cleaned!")

# remove from database too
print("Removing outliers from database...")

# delete bad artists (delete from related tables first because of foreign keys)
for aid in bad_artists:
    cursor.execute("DELETE FROM user_taggedartists_timestamps WHERE artistID = %s", (int(aid),))
    cursor.execute("DELETE FROM user_taggedartists WHERE artistID = %s", (int(aid),))
    cursor.execute("DELETE FROM user_artists WHERE artistID = %s", (int(aid),))
    cursor.execute("DELETE FROM artists WHERE id = %s", (int(aid),))

# delete bad tags
for tid in bad_tags:
    cursor.execute("DELETE FROM user_taggedartists_timestamps WHERE tagID = %s", (int(tid),))
    cursor.execute("DELETE FROM user_taggedartists WHERE tagID = %s", (int(tid),))
    cursor.execute("DELETE FROM tags WHERE tagID = %s", (int(tid),))

# delete bad users
for uid in bad_users:
    cursor.execute("DELETE FROM user_taggedartists_timestamps WHERE userID = %s", (int(uid),))
    cursor.execute("DELETE FROM user_taggedartists WHERE userID = %s", (int(uid),))
    cursor.execute("DELETE FROM user_artists WHERE userID = %s", (int(uid),))
    cursor.execute("DELETE FROM user_friends WHERE userID = %s", (int(uid),))

conn.commit()
print("Database cleaned!")


# ============================================================
# Q3 - Data analysis for music listening and tagging
# ============================================================

print("\n=== Q3: Data Analysis ===\n")

# number of users, tags, artists per month using pandas
print("--- Users, Tags, Artists per month (using Pandas) ---")

monthly_users = user_taggedartists_df.groupby("month")["userID"].nunique()
monthly_tags = user_taggedartists_df.groupby("month")["tagID"].nunique()
monthly_artists = user_taggedartists_df.groupby("month")["artistID"].nunique()

all_months = sorted(user_taggedartists_df["month"].unique())

print(f"\n{'Month':<10} {'Users':<10} {'Tags':<10} {'Artists':<10}")
print("-" * 42)
for m in all_months:
    u = monthly_users.get(m, 0)
    t = monthly_tags.get(m, 0)
    a = monthly_artists.get(m, 0)
    print(f"{m:<10} {u:<10} {t:<10} {a:<10}")

# top 5 artists and tags per month using mysql database
print("\n--- Top 5 Artists per month (using MySQL) ---")
for m in all_months:
    cursor.execute("""
        SELECT a.name, COUNT(*) as cnt
        FROM user_taggedartists uta
        JOIN artists a ON uta.artistID = a.id
        WHERE uta.month = %s
        GROUP BY uta.artistID, a.name
        ORDER BY cnt DESC
        LIMIT 5
    """, (int(m),))
    rows = cursor.fetchall()
    print(f"\nMonth {m}:")
    for r in rows:
        print(f"  {r[0]}: {r[1]}")

print("\n--- Top 5 Tags per month (using MySQL) ---")
for m in all_months:
    cursor.execute("""
        SELECT t.tagValue, COUNT(*) as cnt
        FROM user_taggedartists uta
        JOIN tags t ON uta.tagID = t.tagID
        WHERE uta.month = %s
        GROUP BY uta.tagID, t.tagValue
        ORDER BY cnt DESC
        LIMIT 5
    """, (int(m),))
    rows = cursor.fetchall()
    print(f"\nMonth {m}:")
    for r in rows:
        print(f"  {r[0]}: {r[1]}")


# ============================================================
# Q4 - Calculate similarities
# ============================================================

print("\n=== Q4: Similarities ===\n")

# build user-artist matrix
# rows are users, columns are artists, values are weights
print("Building user-artist matrix...")
user_artist_matrix = user_artists_df.pivot_table(
    index="userID", columns="artistID", values="weight", fill_value=0
)

user_ids = list(user_artist_matrix.index)
matrix = user_artist_matrix.values.astype(float)
print(f"Matrix shape: {matrix.shape}")

# normalize each row so we can compute cosine similarity with dot product
print("Normalizing matrix rows...")
norms = np.linalg.norm(matrix, axis=1, keepdims=True)
norms[norms == 0] = 1  # avoid divide by zero
norm_matrix = matrix / norms

# cosine similarity = dot product of normalized vectors
print("Computing cosine similarity matrix...")
sim_matrix = np.dot(norm_matrix, norm_matrix.T)

# go through the upper triangle to get all pairs
print("Extracting all user pairs...")
n = len(user_ids)
pairs = []
for i in range(n):
    for j in range(i + 1, n):
        pairs.append((user_ids[i], user_ids[j], float(sim_matrix[i][j])))

print(f"Total pairs: {len(pairs)}")

# save similarities to csv file
print("Saving similarities to user-pairs-similarity.dat...")
with open("user-pairs-similarity.dat", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["userID1", "userID2", "similarity"])
    for u1, u2, sim in pairs:
        writer.writerow([u1, u2, round(sim, 6)])
print("Saved!")

# save to database
print("Saving similarities to database...")
cursor.execute("DROP TABLE IF EXISTS user_pairs_similarity")
cursor.execute("""
    CREATE TABLE user_pairs_similarity (
        userID1 INT NOT NULL,
        userID2 INT NOT NULL,
        similarity FLOAT NOT NULL,
        PRIMARY KEY (userID1, userID2)
    )
""")

# batch insert
sim_batch = [(int(u1), int(u2), sim) for u1, u2, sim in pairs]
cursor.executemany(
    "INSERT INTO user_pairs_similarity VALUES (%s, %s, %s)", sim_batch
)
conn.commit()
print("Similarities saved to database!")

# find k-nearest neighbors for k=3 and k=10
print("\nFinding k-nearest neighbors...")

neighbors_k3 = {}
neighbors_k10 = {}

for i in range(n):
    uid = int(user_ids[i])

    # get similarity scores for this user with all others
    sim_row = [(j, sim_matrix[i][j]) for j in range(n) if j != i]

    # sort by similarity descending
    sim_row.sort(key=lambda x: x[1], reverse=True)

    # get neighbor ids
    all_neighbor_ids = [int(user_ids[j]) for j, _ in sim_row]

    neighbors_k3[uid] = all_neighbor_ids[:3]
    neighbors_k10[uid] = all_neighbor_ids[:10]

# save to json file
neighbors_json = {
    "k3": neighbors_k3,
    "k10": neighbors_k10,
}
with open("neighbors-k-users.dat", "w") as f:
    json.dump(neighbors_json, f, indent=2)
print("Saved neighbors-k-users.dat")

# save to database
print("Saving neighbors to database...")
cursor.execute("DROP TABLE IF EXISTS neighbors_k_users")
cursor.execute("""
    CREATE TABLE neighbors_k_users (
        userID INT NOT NULL,
        k INT NOT NULL,
        neighborID INT NOT NULL,
        rank_pos INT NOT NULL,
        PRIMARY KEY (userID, k, rank_pos)
    )
""")

rows_k3 = []
for uid, nbs in neighbors_k3.items():
    for rank, nid in enumerate(nbs):
        rows_k3.append((uid, 3, nid, rank + 1))

rows_k10 = []
for uid, nbs in neighbors_k10.items():
    for rank, nid in enumerate(nbs):
        rows_k10.append((uid, 10, nid, rank + 1))

cursor.executemany("INSERT INTO neighbors_k_users VALUES (%s, %s, %s, %s)", rows_k3)
cursor.executemany("INSERT INTO neighbors_k_users VALUES (%s, %s, %s, %s)", rows_k10)
conn.commit()
print("Neighbors saved to database!")


# ============================================================
# Q5 - Correlation analysis
# ============================================================

print("\n=== Q5: Correlation Analysis ===\n")

# count artists per user
num_artists = user_artists_df.groupby("userID")["artistID"].count()

# count friends per user
num_friends = user_friends_df.groupby("userID")["friendID"].count()

# total listening count per user
total_listening = user_artists_df.groupby("userID")["weight"].sum()

# put it all in one dataframe
all_user_ids = list(set(list(num_artists.index) + list(num_friends.index)))
analysis_df = pd.DataFrame(index=all_user_ids)
analysis_df["num_artists"] = num_artists
analysis_df["num_friends"] = num_friends
analysis_df["total_weight"] = total_listening
analysis_df = analysis_df.fillna(0)

# correlation between number of artists and number of friends
corr1 = np.corrcoef(analysis_df["num_artists"], analysis_df["num_friends"])[0, 1]
print(f"Correlation (artists listened vs friends): {corr1:.4f}")

# correlation between total listening and number of friends
corr2 = np.corrcoef(analysis_df["total_weight"], analysis_df["num_friends"])[0, 1]
print(f"Correlation (total listening count vs friends): {corr2:.4f}")


print("\n=== All done! ===")

# close the database connection
cursor.close()
conn.close()
