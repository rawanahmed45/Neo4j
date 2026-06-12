#!/usr/bin/env bash
set -e

# Create nodes.csv
cat > nodes.csv <<'CSV'
id,name,age,city
1,Alice Johnson,29,Portland
2,Carlos Mendes,34,Seattle
3,Fatima Noor,27,San Francisco
4,Liu Wei,31,San Francisco
5,Emma Thompson,45,Portland
6,David Kim,22,Seattle
7,Sofia Rossi,38,San Diego
8,Omar Haddad,28,San Francisco
9,Grace Lee,26,Portland
10,Michael Brown,40,San Diego
11,Priya Patel,33,Seattle
12,Noah Wilson,24,Portland
CSV

# Create relationships.csv
cat > relationships.csv <<'CSV'
source,target,since,strength
1,2,2015,3
1,3,2018,2
1,9,2017,4
1,5,2005,1
2,6,2019,2
2,11,2010,5
3,4,2016,3
3,8,2014,2
4,8,2012,4
5,9,2006,2
6,11,2020,3
7,10,2011,2
8,11,2013,3
9,12,2019,1
CSV

# Zip them
zip -r karate_graph.zip nodes.csv relationships.csv > /dev/null

echo "Created karate_graph.zip containing nodes.csv and relationships.csv."

# Upload to transfer.sh
# transfer.sh lets you upload and returns a public link. Use another host if you prefer.
echo "Uploading to transfer.sh..."
UPLOAD_URL=$(curl --silent --upload-file ./karate_graph.zip https://transfer.sh/karate_graph.zip)

if [ -z "$UPLOAD_URL" ]; then
  echo "Upload failed. You can manually upload karate_graph.zip to your preferred host."
  exit 1
fi

echo "Upload complete. Download link:"
echo "$UPLOAD_URL"

# Clean up (optional)
# rm nodes.csv relationships.csv karate_graph.zip