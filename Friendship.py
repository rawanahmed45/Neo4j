import os
from neo4j import GraphDatabase

# === Configuration (from env) ===
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "Rawan@123")

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

# === Data: 12 persons and 14 relationships with 'since' and 'strength' ===
PERSONS = [
    {"id": 1, "name": "Alice Johnson",   "age": 29, "city": "Portland"},
    {"id": 2, "name": "Carlos Mendes",   "age": 34, "city": "Seattle"},
    {"id": 3, "name": "Fatima Noor",     "age": 27, "city": "San Francisco"},
    {"id": 4, "name": "Liu Wei",         "age": 31, "city": "San Francisco"},
    {"id": 5, "name": "Emma Thompson",   "age": 45, "city": "Portland"},
    {"id": 6, "name": "David Kim",       "age": 22, "city": "Seattle"},
    {"id": 7, "name": "Sofia Rossi",     "age": 38, "city": "San Diego"},
    {"id": 8, "name": "Omar Haddad",     "age": 28, "city": "San Francisco"},
    {"id": 9, "name": "Grace Lee",       "age": 26, "city": "Portland"},
    {"id": 10,"name": "Michael Brown",   "age": 40, "city": "San Diego"},
    {"id": 11,"name": "Priya Patel",     "age": 33, "city": "Seattle"},
    {"id": 12,"name": "Noah Wilson",     "age": 24, "city": "Portland"},
]

# relationships: source, target, since, strength
RELATIONSHIPS = [
    {"source": 1, "target": 2,  "since": 2015, "strength": 3},
    {"source": 1, "target": 3,  "since": 2018, "strength": 2},
    {"source": 1, "target": 9,  "since": 2017, "strength": 4},
    {"source": 1, "target": 5,  "since": 2005, "strength": 1},
    {"source": 2, "target": 6,  "since": 2019, "strength": 2},
    {"source": 2, "target": 11, "since": 2010, "strength": 5},
    {"source": 3, "target": 4,  "since": 2016, "strength": 3},
    {"source": 3, "target": 8,  "since": 2014, "strength": 2},
    {"source": 4, "target": 8,  "since": 2012, "strength": 4},
    {"source": 5, "target": 9,  "since": 2006, "strength": 2},
    {"source": 6, "target": 11, "since": 2020, "strength": 3},
    {"source": 7, "target": 10, "since": 2011, "strength": 2},
    {"source": 8, "target": 11, "since": 2013, "strength": 3},
    {"source": 9, "target": 12, "since": 2019, "strength": 1},
]


def create_constraint(tx):
    tx.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Person) REQUIRE p.id IS UNIQUE")


def create_nodes(tx, persons):
    tx.run("""
    UNWIND $persons AS row
    MERGE (p:Person {id: toInteger(row.id)})
    SET p.name = row.name, p.age = toInteger(row.age), p.city = row.city
    """, persons=persons)


def create_typed_relationships(tx, rels):
    # We'll create 3 batches by strength thresholds to set explicit types
    # FRIEND_STRONG: strength >= 4
    tx.run("""
    UNWIND $rels AS r
    WITH r WHERE r.strength >= 4
    MATCH (a:Person {id: toInteger(r.source)}), (b:Person {id: toInteger(r.target)})
    MERGE (a)-[rr:FRIEND_STRONG]->(b)
    SET rr.since = toInteger(r.since), rr.strength = toInteger(r.strength)
    """, rels=rels)

    # FRIEND_MEDIUM: strength 2..3
    tx.run("""
    UNWIND $rels AS r
    WITH r WHERE r.strength >= 2 AND r.strength < 4
    MATCH (a:Person {id: toInteger(r.source)}), (b:Person {id: toInteger(r.target)})
    MERGE (a)-[rr:FRIEND_MEDIUM]->(b)
    SET rr.since = toInteger(r.since), rr.strength = toInteger(r.strength)
    """, rels=rels)

    # FRIEND_WEAK: strength <= 1
    tx.run("""
    UNWIND $rels AS r
    WITH r WHERE r.strength <= 1
    MATCH (a:Person {id: toInteger(r.source)}), (b:Person {id: toInteger(r.target)})
    MERGE (a)-[rr:FRIEND_WEAK]->(b)
    SET rr.since = toInteger(r.since), rr.strength = toInteger(r.strength)
    """, rels=rels)


def show_counts(tx):
    res_nodes = tx.run("MATCH (p:Person) RETURN count(p) AS persons").single()
    res_rels = tx.run("MATCH ()-[r]->() RETURN count(r) AS relationships").single()
    print(f"Counts -> persons: {res_nodes['persons']}, relationships: {res_rels['relationships']}")


def preview_strong(tx):
    print("Preview FRIEND_STRONG relationships:")
    for record in tx.run("""
    MATCH (a:Person)-[r:FRIEND_STRONG]->(b:Person)
    RETURN a.id AS fromId, a.name AS fromName, b.id AS toId, b.name AS toName, r.since AS since, r.strength AS strength
    ORDER BY fromId, toId
    """):
        print(record)


def convert_specific_strong_to_weak(tx, src, tgt, preserve_strength=True):
    # Convert one specific FRIEND_STRONG between src->tgt to FRIEND_WEAK
    if preserve_strength:
        q = """
        MATCH (a:Person {id:$src})-[r:FRIEND_STRONG]->(b:Person {id:$tgt})
        MERGE (a)-[nr:FRIEND_WEAK]->(b)
        SET nr.since = r.since, nr.strength = r.strength
        WITH r
        DELETE r
        RETURN 'converted' AS status
        """
    else:
        q = """
        MATCH (a:Person {id:$src})-[r:FRIEND_STRONG]->(b:Person {id:$tgt})
        MERGE (a)-[nr:FRIEND_WEAK]->(b)
        SET nr.since = r.since, nr.strength = 1
        WITH r
        DELETE r
        RETURN 'converted' AS status
        """
    return tx.run(q, src=src, tgt=tgt).single()


def remove_node_property(tx, person_id, prop):
    print(f"Removing property '{prop}' from Person id={person_id}")
    res = tx.run(f"""
    MATCH (p:Person {{id:$id}})
    REMOVE p.{prop}
    RETURN p.id AS id, p.name AS name
    """, id=person_id).single()
    return res


def update_node_property(tx, person_id, changes: dict):
    # changes: dict of property -> value
    set_clauses = ", ".join([f"p.{k} = ${k}" for k in changes.keys()])
    params = {"id": person_id}
    params.update(changes)
    q = f"""
    MATCH (p:Person {{id:$id}})
    SET {set_clauses}
    RETURN p.id AS id, p.name AS name, {', '.join([f'p.{k} AS {k}' for k in changes.keys()])}
    """
    return tx.run(q, **params).single()


def update_relationship_increment_strength(tx, src, tgt, amount=1):
    # find any friendship type between src -> tgt and increment strength
    q = """
    MATCH (a:Person {id:$src})-[r]->(b:Person {id:$tgt})
    WHERE type(r) IN ['FRIEND_STRONG','FRIEND_MEDIUM','FRIEND_WEAK']
    SET r.strength = coalesce(r.strength,0) + $amount
    RETURN type(r) AS relType, r.strength AS newStrength
    """
    return tx.run(q, src=src, tgt=tgt, amount=amount).single()


def find_nodes_by_city(tx, city):
    print(f"Nodes in city = {city}:")
    for rec in tx.run("MATCH (p:Person) WHERE p.city = $city RETURN p.id AS id, p.name AS name, p.age AS age ORDER BY id", city=city):
        print(rec)


def find_nodes_by_degree(tx, min_degree):
    print(f"Nodes with degree > {min_degree}:")
    for rec in tx.run("MATCH (p:Person) WHERE size((p)--()) > $min RETURN p.id AS id, p.name AS name, size((p)--()) AS degree ORDER BY degree DESC", min=min_degree):
        print(rec)


def find_relationships_condition(tx):
    print("Relationships with since < 2015 OR strength >= 3:")
    for rec in tx.run("""
    MATCH (a:Person)-[r]->(b:Person)
    WHERE type(r) IN ['FRIEND_STRONG','FRIEND_MEDIUM','FRIEND_WEAK'] AND (r.since < 2015 OR r.strength >= 3)
    RETURN a.id AS source, type(r) AS relType, b.id AS target, r.since AS since, r.strength AS strength
    ORDER BY r.since
    """):
        print(rec)


def detach_delete_node(tx, person_id):
    print(f"Detaching and deleting Person id={person_id}")
    tx.run("MATCH (p:Person {id:$id}) DETACH DELETE p", id=person_id)


def main():
    with driver.session() as session:
        # 1) Create constraint & data
        session.write_transaction(create_constraint)
        session.write_transaction(create_nodes, PERSONS)
        session.write_transaction(create_typed_relationships, RELATIONSHIPS)
        print("Created nodes and typed relationships.")

        # Show counts
        session.read_transaction(show_counts)

        # Preview typed strong relationships
        session.read_transaction(preview_strong)

        # Example conversion: convert the STRONG relationship 1->9 to WEAK (preserve strength)
        res = session.write_transaction(convert_specific_strong_to_weak, 1, 9, True)
        print("Convert specific strong->weak result:", res)

        # Remove a node property: remove city from Person id=5
        res = session.write_transaction(remove_node_property, 5, "city")
        print("Removed property, sample result:", dict(res) if res else None)

        # Update a node property: set status and change age for id=3
        res = session.write_transaction(update_node_property, 3, {"age": 28, "status": "active"})
        print("Updated node 3:", dict(res) if res else None)

        # Update a relationship property: increment strength between 1->2
        rel_res = session.write_transaction(update_relationship_increment_strength, 1, 2, 1)
        print("Relationship updated:", dict(rel_res) if rel_res else None)

        # Find nodes by city and by degree
        session.read_transaction(find_nodes_by_city, "San Francisco")
        session.read_transaction(find_nodes_by_degree, 2)

        # Find relationships by condition
        session.read_transaction(find_relationships_condition)

        # Delete a node (detach delete) - example: delete Person id=12
        session.write_transaction(detach_delete_node, 12)
        print("Deleted node with id=12 (and its relationships).")

        # Final counts
        session.read_transaction(show_counts)


if __name__ == "__main__":
    try:
        main()
    finally:
        driver.close()