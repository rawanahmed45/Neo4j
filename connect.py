import os
from neo4j import GraphDatabase

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "Carla@123")
NEO4J_DB = os.getenv("NEO4J_DB", "neo4j")

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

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
    tx.run("""
    UNWIND $rels AS r
    WITH r WHERE r.strength >= 4
    MATCH (a:Person {id: toInteger(r.source)}), (b:Person {id: toInteger(r.target)})
    MERGE (a)-[rr:FRIEND_STRONG]->(b)
    SET rr.since = toInteger(r.since), rr.strength = toInteger(r.strength)
    """, rels=rels)
    tx.run("""
    UNWIND $rels AS r
    WITH r WHERE r.strength >= 2 AND r.strength < 4
    MATCH (a:Person {id: toInteger(r.source)}), (b:Person {id: toInteger(r.target)})
    MERGE (a)-[rr:FRIEND_MEDIUM]->(b)
    SET rr.since = toInteger(r.since), rr.strength = toInteger(r.strength)
    """, rels=rels)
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
    for rec in tx.run("MATCH (p:Person) WHERE COUNT { (p)--() } > $min RETURN p.id AS id, p.name AS name, COUNT { (p)--() } AS degree ORDER BY degree DESC", min=min_degree):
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
    
    with driver.session(database=NEO4J_DB) as session:
        session.execute_write(create_constraint)
        session.execute_write(create_nodes, PERSONS)
        session.execute_write(create_typed_relationships, RELATIONSHIPS)
        print(f"Created nodes and typed relationships in database '{NEO4J_DB}'.")

        session.execute_read(show_counts)

        session.execute_read(preview_strong)

        res = session.execute_write(convert_specific_strong_to_weak, 1, 9, True)
        print("Convert specific strong->weak result:", res)

        res = session.execute_write(remove_node_property, 5, "city")
        print("Removed property, sample result:", dict(res) if res else None)

        res = session.execute_write(update_node_property, 3, {"age": 28, "status": "active"})
        print("Updated node 3:", dict(res) if res else None)

        rel_res = session.execute_write(update_relationship_increment_strength, 1, 2, 1)
        print("Relationship updated:", dict(rel_res) if rel_res else None)

        session.execute_read(find_nodes_by_city, "San Francisco")
        session.execute_read(find_nodes_by_degree, 2)

        session.execute_read(find_relationships_condition)

        session.execute_write(detach_delete_node, 12)
        print("Deleted node with id=12 (and its relationships).")

        session.execute_read(show_counts)

if __name__ == "__main__":
    try:
        main()
    finally:
        driver.close()