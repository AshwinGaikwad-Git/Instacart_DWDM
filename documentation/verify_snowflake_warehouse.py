"""Read-only Snowflake warehouse verification and jury diagram."""
import argparse
import ast
import getpass
import json
import re
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path
from textwrap import wrap

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "documentation"
DB = "INSTACART_JURY_DW"
SCHEMAS = ("RAW", "DW", "ANALYTICS")
FACT = "FACT_ORDER_ITEMS"
DIMS = ("DIM_CUSTOMER", "DIM_ORDER", "DIM_PRODUCT")
TABLES = (FACT, *DIMS)


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def table(name):
    return f'{DB}.DW.{identifier(name)}'


def local():
    model = next((ROOT / "powerbi/RetailOverview").glob("*.SemanticModel/definition/tables/DIM_PRODUCT.tmdl"))
    sql = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.sql") if ".venv" not in p.parts)
    columns = [
        {"name": name.strip("'"), "power_bi_type": typ}
        for name, typ in re.findall(r"^\tcolumn (.+)\n\t\tdataType: (\w+)", model.read_text(encoding="utf-8-sig"), re.M)
    ]
    return {
        "database": DB, "verification": "local_evidence_only", "collected_at_utc": None,
        "schemas": {s: {"visible": None, "objects": None} for s in SCHEMAS},
        "dw_tables": {t: {"status": "owner-reported", "row_count": None, "columns": None, "primary_keys": None, "foreign_keys": None} for t in TABLES},
        "power_bi_mapping": {"source": DB + ".DW.DIM_PRODUCT", "columns": columns},
        "sql_files": sql, "joins": [], "grain_checks": [],
        "grain": "Unverified. The table name alone cannot establish the fact grain.",
        "schema_type": "Possible star layout; its relationships need live verification.",
        "issues": ["Snowflake session unavailable. RAW and ANALYTICS inventories, DW types, declared keys, exact counts, grain and joins are pending."],
    }


def verified_connection_options():
    # Read settings without importing or running the test's top-level login code.
    source = (ROOT / "src/test_snowflake.py").read_text(encoding="utf-8-sig")
    calls = [node for node in ast.walk(ast.parse(source))
             if isinstance(node, ast.Call) and ast.unparse(node.func) == "snowflake.connector.connect"]
    if len(calls) != 1:
        raise ValueError("Expected one connector call in src/test_snowflake.py.")
    permitted = {"account", "user", "warehouse", "database", "schema", "authenticator", "login_timeout", "role"}
    options = {kw.arg: ast.literal_eval(kw.value) for kw in calls[0].keywords if kw.arg in permitted}
    required = permitted - {"role"}
    if not required <= options.keys() or options["database"] != DB or options["schema"] != "DW":
        raise ValueError("The connection test settings do not match the warehouse being inspected.")
    return options


def connect():
    import snowflake.connector
    if not sys.stdin.isatty():
        raise RuntimeError("Run in an interactive local terminal.")
    options = verified_connection_options()
    options.update(client_store_temporary_credential=False, client_request_mfa_token=False)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        options["password"] = getpass.getpass("Snowflake password (hidden): ")
    try:
        return snowflake.connector.connect(**options)
    finally:
        options.pop("password", None)


def execute_read_only(cursor, statement):
    if not re.match(r"^(SELECT|SHOW|DESCRIBE)\s", statement, re.IGNORECASE):
        raise ValueError("Only read-only SELECT, SHOW and DESCRIBE queries are permitted.")
    cursor.execute(statement, timeout=180, num_statements=1)


def collect(conn):
    from snowflake.connector import DictCursor
    from snowflake.connector.errors import Error
    m = local()
    m.update(verification="live_read_only", collected_at_utc=datetime.now(timezone.utc).isoformat(), issues=[])
    with conn.cursor(DictCursor) as cursor:
        def q(label, statement):
            try:
                execute_read_only(cursor, statement)
                return [{k.lower(): v for k, v in row.items()} for row in cursor.fetchall()]
            except Error as exc:
                m["issues"].append(f"{label} unavailable (Snowflake code {exc.errno or 'unknown'}).")
                return None

        current_role = q("Effective role", "SELECT CURRENT_ROLE() AS ROLE_NAME")
        if current_role and (current_role[0]["role_name"] or "").upper() == "ACCOUNTADMIN":
            warning = "ACCOUNTADMIN has broad account privileges. This collector runs only SELECT, SHOW and DESCRIBE."
            print("WARNING: " + warning, file=sys.stderr)
            m["issues"].append(warning)
        info = DB + ".INFORMATION_SCHEMA."
        scope = "('RAW','DW','ANALYTICS')"
        schemas = q("Schemas", f"SELECT SCHEMA_NAME FROM {info}SCHEMATA WHERE SCHEMA_NAME IN {scope}")
        objects = q("Objects", f"SELECT TABLE_SCHEMA,TABLE_NAME,TABLE_TYPE FROM {info}TABLES WHERE TABLE_SCHEMA IN {scope} ORDER BY TABLE_SCHEMA,TABLE_NAME")
        cols = q("Columns", f"SELECT TABLE_SCHEMA,TABLE_NAME,COLUMN_NAME,ORDINAL_POSITION,DATA_TYPE,IS_NULLABLE,NUMERIC_PRECISION,NUMERIC_SCALE,CHARACTER_MAXIMUM_LENGTH FROM {info}COLUMNS WHERE TABLE_SCHEMA IN {scope} ORDER BY TABLE_SCHEMA,TABLE_NAME,ORDINAL_POSITION")
        pk = q("Declared primary keys", f"SHOW PRIMARY KEYS IN SCHEMA {DB}.DW")
        fk = q("Declared foreign keys", f"SHOW IMPORTED KEYS IN SCHEMA {DB}.DW")
        for schema, data in m["schemas"].items():
            data["visible"] = None if schemas is None else any(r["schema_name"] == schema for r in schemas)
            data["objects"] = None if objects is None else [
                {"name": r["table_name"], "type": r["table_type"], "columns": None if cols is None else [
                    {k:v for k,v in c.items() if k not in ("table_schema","table_name")} for c in cols
                    if c["table_schema"]==schema and c["table_name"]==r["table_name"]]}
                for r in objects if r["table_schema"]==schema]
        inventory = {r["name"]:r for r in m["schemas"]["DW"]["objects"] or []}
        for name,t in m["dw_tables"].items():
            count=q(name+" exact count",f"SELECT COUNT(*) AS N FROM {table(name)}")
            t.update(
                status="verified" if name in inventory or count else "unverified under selected role",
                row_count=count[0]["n"] if count else None,
                columns=inventory.get(name,{}).get("columns"),
                primary_keys=None if pk is None else [
                    {k:r.get(k) for k in ("constraint_name","column_name","key_sequence")} for r in pk if r["table_name"]==name],
                foreign_keys=None if fk is None else [
                    {k:r.get(k) for k in ("fk_name","fkcolumn_name","pktable_database","pktable_schema","pktable_name","pkcolumn_name","key_sequence")}
                    for r in fk if r["fktable_name"]==name],
            )
            for r in t["foreign_keys"] or []:
                m["joins"].append({"from_table":name,"from_column":r["fkcolumn_name"],"to_table":r["pktable_name"],
                                   "to_column":r["pkcolumn_name"],"to_schema":r["pktable_schema"],"to_database":r["pktable_database"],
                                   "kind":"declared foreign key","constraint":r["fk_name"]})
        fields={n:{c["column_name"] for c in t["columns"] or []} for n,t in m["dw_tables"].items()}
        candidates = {
            "DIM_CUSTOMER": ("CUSTOMER_KEY","CUSTOMER_ID","USER_ID"),
            "DIM_ORDER": ("ORDER_KEY","ORDER_ID"),
            "DIM_PRODUCT": ("PRODUCT_KEY","PRODUCT_ID"),
        }
        def direct(d):
            return [r for r in m["joins"] if r["from_table"]==FACT and r["to_table"]==d and r["to_schema"]=="DW" and r["to_database"]==DB]
        for dim, keys in candidates.items():
            if direct(dim):
                continue
            for key in keys:
                if key not in fields[FACT] & fields[dim]:
                    continue
                k=identifier(key)
                stats=q(dim+" key uniqueness",f"SELECT COUNT(*) N, COUNT({k}) NONNULL, COUNT(DISTINCT {k}) DISTINCT_KEYS FROM {table(dim)}")
                if not stats or not stats[0]["n"] or not (stats[0]["n"]==stats[0]["nonnull"]==stats[0]["distinct_keys"]):
                    continue
                join=q(dim+" join coverage",f"SELECT COUNT(*) N, COUNT(f.{k}) NONNULL, COUNT(d.{k}) MATCHED FROM {table(FACT)} f LEFT JOIN {table(dim)} d ON f.{k}=d.{k}")
                if join and 0 < join[0]["nonnull"] == join[0]["matched"]:
                    m["joins"].append({"from_table":FACT,"from_column":key,"to_table":dim,"to_column":key,
                                       "to_schema":"DW","to_database":DB,"kind":"data-validated logical join",
                                       "null_fact_rows":join[0]["n"]-join[0]["nonnull"],"unmatched_non_null":0})
                    break
        def fact_key(dim):
            keys = {r["from_column"] for r in direct(dim)}
            return next(iter(keys)) if len(keys)==1 else next((k for k in candidates[dim] if k in fields[FACT]),None)
        order, product = fact_key("DIM_ORDER"), fact_key("DIM_PRODUCT")
        m["grain"]="Unverified. No unique, non-null order-item key pair was confirmed."
        for field in (product,"ADD_TO_CART_ORDER"):
            if not order or not field or field == order or field not in fields[FACT]:
                continue
            a,b=map(identifier,(order,field))
            evidence=q("Fact grain",f"SELECT COUNT(*) PAIRS, COALESCE(SUM(N),0) TOTAL_ROWS, COALESCE(SUM(IFF({a} IS NULL OR {b} IS NULL,N,0)),0) NULL_ROWS FROM (SELECT {a},{b},COUNT(*) N FROM {table(FACT)} GROUP BY {a},{b})")
            if evidence:
                check={"columns":[order,field],**evidence[0]}
                m["grain_checks"].append(check)
                if check["total_rows"] and check["pairs"]==check["total_rows"] and not check["null_rows"]:
                    m["grain"]=f"One row per ({order}, {field}), verified by data uniqueness and null checks."
                    break
        labels = [r for r in m["joins"] if r["from_table"] in DIMS]
        m["schema_type"]=("Snowflake-style dimension links are declared." if labels and any(r["to_table"]!=FACT for r in labels)
                           else "Star schema in the verified four-table scope." if all(direct(d) for d in DIMS) and fk is not None
                           else "Schema type unverified for the four-table scope.")
        if not m["sql_files"]:
            m["issues"].append("No project SQL scripts found; inferred joins were checked against data where possible.")
        for s,data in m["schemas"].items():
            if data["visible"] is not True:m["issues"].append(s+" not verified under the selected role.")
        if all(result is None for result in (schemas, objects, cols, pk, fk)) and all(
            entry["row_count"] is None for entry in m["dw_tables"].values()
        ):
            raise RuntimeError("No warehouse metadata or count query completed.")
    return m


def verify_order_customer(conn, metadata):
    from snowflake.connector import DictCursor

    for name in ("DIM_ORDER", "DIM_CUSTOMER"):
        fields = {c["column_name"] for c in metadata["dw_tables"][name]["columns"] or []}
        if "USER_ID" not in fields:
            raise ValueError("USER_ID is not recorded in both saved dimension definitions.")

    with conn.cursor(DictCursor) as cursor:
        execute_read_only(cursor, "SELECT CURRENT_ROLE() AS ROLE_NAME")
        if (cursor.fetchone()["ROLE_NAME"] or "").upper() == "ACCOUNTADMIN":
            print("WARNING: ACCOUNTADMIN has broad privileges. This check uses only SELECT.", file=sys.stderr)
        execute_read_only(
            cursor,
            f"SELECT COUNT(*) AS CUSTOMER_ROWS, COUNT(USER_ID) AS NONNULL_CUSTOMER_IDS, "
            f"COUNT(DISTINCT USER_ID) AS DISTINCT_CUSTOMER_IDS FROM {table('DIM_CUSTOMER')}",
        )
        evidence = {key.lower(): value for key, value in cursor.fetchone().items()}
        execute_read_only(
            cursor,
            f"SELECT COUNT(*) AS ORDER_ROWS, COUNT(o.USER_ID) AS NONNULL_ORDER_IDS, "
            f"COUNT(IFF(o.USER_ID IS NOT NULL AND c.USER_ID IS NULL, 1, NULL)) AS UNMATCHED_ORDER_ROWS "
            f"FROM {table('DIM_ORDER')} o LEFT JOIN "
            f"(SELECT DISTINCT USER_ID FROM {table('DIM_CUSTOMER')} WHERE USER_ID IS NOT NULL) c "
            "ON o.USER_ID = c.USER_ID",
        )
        evidence.update({key.lower(): value for key, value in cursor.fetchone().items()})

    evidence["checked_at_utc"] = datetime.now(timezone.utc).isoformat()
    evidence["verified"] = (
        0 < evidence["customer_rows"] == evidence["nonnull_customer_ids"] == evidence["distinct_customer_ids"]
        and 0 < evidence["order_rows"] == evidence["nonnull_order_ids"]
        and evidence["unmatched_order_rows"] == 0
    )
    metadata["order_customer_check"] = evidence
    metadata["joins"] = [r for r in metadata["joins"] if not (
        r["from_table"] == "DIM_ORDER" and r["to_table"] == "DIM_CUSTOMER"
        and r["from_column"] == r["to_column"] == "USER_ID"
        and r["to_database"] == DB and r["to_schema"] == "DW"
        and r["kind"] == "data-validated logical join"
    )]
    if evidence["verified"]:
        metadata["joins"].append({
            "from_table": "DIM_ORDER", "from_column": "USER_ID",
            "to_table": "DIM_CUSTOMER", "to_column": "USER_ID",
            "to_database": DB, "to_schema": "DW", "kind": "data-validated logical join",
        })
    metadata["schema_type"] = schema_assessment(metadata)
    return metadata


def schema_assessment(m):
    edges = {(j["from_table"], j["to_table"]) for j in m["joins"]
             if j["to_database"] == DB and j["to_schema"] == "DW"}
    if {(FACT, "DIM_ORDER"), (FACT, "DIM_PRODUCT"), ("DIM_ORDER", "DIM_CUSTOMER")} <= edges:
        return "Snowflake-style dimensional layout. Customer is reached through the order dimension."
    if {(FACT, dim) for dim in DIMS} <= edges:
        return "Star layout in the four verified tables. The fact joins directly to all three dimensions."
    if "order_customer_check" in m:
        return "Classification unresolved. The USER_ID check did not establish a complete customer link."
    return "Classification pending. The verified fact joins reach order and product; customer linkage needs verification."


def report(m):
    out=["# Instacart Data Warehouse Architecture","",f"Database: **{DB}**",f"Verification: **{m['verification'].replace('_',' ')}**","",
         "## Data flow","",
         "Instacart CSVs → Snowflake RAW → Snowflake DW → ANALYTICS → Python and Power BI.",
         "This is the project flow. Deployed lineage between schemas has not been established. The PBIP directly imports DW.DIM_PRODUCT; the Python jobs read analytical CSV exports.","",
         "## Schemas and visible objects",""]
    for schema, v in m["schemas"].items():
        status={True:"visible",False:"not visible under selected role",None:"unverified"}[v["visible"]]
        objects=", ".join(f"{r['name']} ({r['type']})" for r in v["objects"] or [])
        out.append(f"- **{schema}** — {status}. {objects or 'No verified objects listed.'}")
    out+=["","## DW metadata",""]
    for name,t in m["dw_tables"].items():
        count=t["row_count"]
        out.extend([f"### {name}","",f"Status: {t['status']}. Exact rows: {format(count,',') if count is not None else 'unverified'}.",""])
        if t["columns"]:
            out.extend(["| Column | Snowflake type | Nullable |","|---|---|---|"])
            for c in t["columns"]:
                typ=c["data_type"]
                if c["numeric_precision"] is not None and c["numeric_scale"] is not None:
                    typ+=f"({c['numeric_precision']},{c['numeric_scale']})"
                elif c["character_maximum_length"] is not None:
                    typ+=f"({c['character_maximum_length']})"
                out.append(f"| {c['column_name']} | {typ} | {c['is_nullable']} |")
            out.append("")
        else:out.extend(["Warehouse column types are unverified.",""])
        pk,fk=t["primary_keys"],t["foreign_keys"]
        out.append("- Declared primary key: "+("unverified" if pk is None else ", ".join(x["column_name"] for x in sorted(pk,key=lambda x:x["key_sequence"])) or "none visible"))
        out.append("- Declared foreign keys: "+("unverified" if fk is None else "; ".join(x["fkcolumn_name"]+" → "+x["pktable_name"]+"."+x["pkcolumn_name"] for x in fk) or "none visible"))
        out.append("")
    out+=["## Grain and relationships","",m["grain"],schema_assessment(m),""]
    for r in m["joins"]:
        out.append(f"- {r['from_table']}.{r['from_column']} → {r['to_schema']}.{r['to_table']}.{r['to_column']} ({r['kind']}).")
    if not m["joins"]:out.append("No key relationship could be verified.")
    check = m.get("order_customer_check")
    out += ["", "### Order-to-customer join check", ""]
    if check:
        out.append(
            f"Checked at {check['checked_at_utc']}. Customer rows: {check['customer_rows']:,}; "
            f"non-null customer IDs: {check['nonnull_customer_ids']:,}; distinct customer IDs: {check['distinct_customer_ids']:,}. "
            f"Order rows: {check['order_rows']:,}; non-null order USER_ID values: {check['nonnull_order_ids']:,}; "
            f"unmatched non-null orders: {check['unmatched_order_rows']:,}."
        )
        out.append("The logical join passed the uniqueness and coverage checks." if check["verified"] else
                   "The check did not establish a unique, complete many-to-one join.")
    else:
        out.append("USER_ID exists in both dimensions. Uniqueness and match coverage have not been checked, so this link is omitted.")
    if m.get("collected_at_utc"):
        out.append(f"Base metadata and exact row counts were collected at {m['collected_at_utc']}.")
    out+=["","## Local Power BI mapping","",
           ", ".join(f"{c['name']} ({c['power_bi_type']})" for c in m["power_bi_mapping"]["columns"]),
           "", "These are local model types. Snowflake data types and constraints require live metadata.","",
           "## Verification limits",""]
    out.extend("- "+x for x in m["issues"])
    if not m["sql_files"]:out.append("- No standalone SQL scripts were found in the workspace.")
    return "\n".join(out)+"\n"


def diagram(m):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, FancyArrowPatch
    navy,teal,ink,pale,border="#101D35","#007B7E","#40546F","#EFF5F9","#D4E1EB"
    fig=plt.figure(figsize=(16,9),facecolor="white")
    def txt(x,y,t,size,color=ink,bold=False,**kw):
        fig.text(x,y,t,fontsize=size,color=color,weight="bold" if bold else "normal",va="center",**kw)
    def box(x,y,w,h,fill,edge="none"):
        fig.add_artist(Rectangle((x,y),w,h,transform=fig.transFigure,facecolor=fill,edgecolor=edge,zorder=-2))
    def arrow(a,b,dash):
        fig.add_artist(FancyArrowPatch(a,b,transform=fig.transFigure,arrowstyle="-|>",mutation_scale=12,color=teal,
                                     linewidth=1.2,linestyle="--" if dash else "-"))
    box(0,.988,1,.012,teal)
    txt(.048,.932,"INSTACART DWDM  /  SNOWFLAKE",11,teal,True)
    txt(.048,.873,"Data Warehouse Architecture",32,navy,True)
    live=m["verification"]=="live_read_only"
    txt(.048,.820,DB+("  /  Live metadata under selected role" if live else "  /  Local evidence only"),14)
    labels=[("Instacart CSVs","Source data")]+[(s,{True:"Schema visible",False:"Not visible",None:"Live verification pending"}[m["schemas"][s]["visible"]]) for s in SCHEMAS]+[("Python and Power BI","Analysis and reporting")]
    for i,(title,detail) in enumerate(labels):
        x=.048+i*.184
        box(x,.691,.166,.086,pale,border)
        txt(x+.083,.749,title,13,navy,True,ha="center")
        txt(x+.083,.716,detail,9,ha="center")
        if i<4:arrow((x+.167,.733),(x+.183,.733),True)
    txt(.048,.660,"Conceptual flow above. RAW, DW and ANALYTICS visibility is recorded separately from lineage.",10)
    if live:
        stamp = (m.get("collected_at_utc") or "")[:10]
        txt(.048,.625,f"DW  /  Verified Snowflake snapshot  {stamp}",11,navy,True)
        txt(.951,.625,"No declared PK or FK in these four tables." if all(
            t["primary_keys"] == [] and t["foreign_keys"] == [] for t in m["dw_tables"].values()
        ) else "PK and FK labels indicate declared constraints.",10,ink,ha="right")
    positions = {
        FACT: (.048,.321,.269,.273),
        "DIM_ORDER": (.391,.358,.257,.236),
        "DIM_CUSTOMER": (.742,.467,.209,.127),
        "DIM_PRODUCT": (.391,.105,.257,.218),
    }
    for name,(x,y,w,h) in positions.items():
        entry=m["dw_tables"][name]
        box(x,y,w,h,"white",border)
        box(x,y+h-.039,w,.039,navy)
        txt(x+.012,y+h-.019,name,12,"white",True)
        count=entry["row_count"]
        txt(x+.012,y+h-.061,f"{count:,} rows" if count is not None else "Exact row count unverified",10.5,navy,True)
        pk = {r["column_name"] for r in entry["primary_keys"] or []}
        fk = {r["fkcolumn_name"] for r in entry["foreign_keys"] or []}
        logical = {r["from_column"] for r in m["joins"] if r["from_table"] == name
                   and r["kind"] == "data-validated logical join"} | {
            r["to_column"] for r in m["joins"] if r["to_table"] == name and r["to_schema"] == "DW"
            and r["to_database"] == DB and r["kind"] == "data-validated logical join"
        }
        columns = [r["column_name"] for r in entry["columns"] or []]
        if not columns and name == "DIM_PRODUCT":
            columns = [r["name"] for r in m["power_bi_mapping"]["columns"]]
        for i,col in enumerate(columns):
            badge = " / ".join(v for values,v in ((pk,"PK"),(fk,"FK"),(logical,"JOIN KEY")) if col in values)
            row_y = y+h-.087-i*.021
            txt(x+.012,row_y,col,9.2,teal if badge else ink,bool(badge))
            if badge:
                txt(x+w-.011,row_y,badge,7.3,teal,True,ha="right")
        if not live and name == "DIM_PRODUCT":
            txt(x+.012,y+.010,"Local Power BI mapping",7.5)

    connectors = {
        (FACT,"DIM_ORDER"): ((.318,.531),(.389,.531),(.352,.553)),
        (FACT,"DIM_PRODUCT"): ((.318,.354),(.389,.25),(.344,.260)),
        ("DIM_ORDER","DIM_CUSTOMER"): ((.65,.508),(.740,.508),(.695,.533)),
    }
    for edge,(start,end,label_at) in connectors.items():
        matches = [r for r in m["joins"] if (r["from_table"],r["to_table"]) == edge
                   and r["to_schema"] == "DW" and r["to_database"] == DB]
        if matches:
            arrow(start,end,all(r["kind"] != "declared foreign key" for r in matches))
            labels = [r["from_column"] if r["from_column"]==r["to_column"]
                      else r["from_column"]+" / "+r["to_column"] for r in matches]
            txt(*label_at,", ".join(dict.fromkeys(labels)),8.1,teal,True,ha="center")
    txt(.048,.272,"FACT GRAIN",10,teal,True)
    for i,ln in enumerate(wrap(m["grain"],45)):
        txt(.048,.244-i*.026,ln,9.5,navy)
    txt(.742,.409,"SCHEMA ASSESSMENT",10,teal,True)
    for i,ln in enumerate(wrap(schema_assessment(m),35)):
        txt(.742,.380-i*.026,ln,9.2,navy)
    if live and "order_customer_check" not in m and not any(
        r["from_table"]=="DIM_ORDER" and r["to_table"]=="DIM_CUSTOMER" and r["to_schema"]=="DW"
        and r["to_database"]==DB for r in m["joins"]
    ):
        for i,ln in enumerate(wrap("Both dimensions contain USER_ID. Match coverage is unverified.",34)):
            txt(.742,.243-i*.025,ln,8.5)
    box(.048,.084,.903,.0015,border)
    txt(.048,.059,"Teal dashed link = data-validated join   /   Solid link = declared foreign key   /   PK = declared primary key",9.3)
    txt(.048,.030,"Power BI imports DW.DIM_PRODUCT directly. Python reads local analytical exports. Full metadata appears in the schema summary.",8.8)
    fig.savefig(OUT/"warehouse_architecture.png",dpi=220,facecolor="white")
    fig.savefig(OUT/"warehouse_architecture.pdf",facecolor="white",metadata={"Title":"Instacart Data Warehouse Architecture"})
    plt.close(fig)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    modes=ap.add_mutually_exclusive_group()
    modes.add_argument("--local-evidence",action="store_true")
    modes.add_argument("--render-saved",action="store_true",help="Update the diagram and summary using the saved metadata.")
    modes.add_argument("--verify-order-customer",action="store_true",help="Read-only USER_ID uniqueness and join coverage check.")
    args=ap.parse_args()
    metadata=OUT/"warehouse_metadata.json"
    if args.local_evidence:
        if metadata.exists() and json.loads(metadata.read_text(encoding="utf-8"))["verification"]=="live_read_only":
            raise SystemExit("Existing live metadata preserved.")
        m=local()
    elif args.render_saved:
        m=json.loads(metadata.read_text(encoding="utf-8-sig"))
    else:
        try:
            with connect() as conn:
                if args.verify_order_customer:
                    m=json.loads(metadata.read_text(encoding="utf-8-sig"))
                    if m["verification"]!="live_read_only":
                        raise ValueError("This check requires previously collected live metadata.")
                    m=verify_order_customer(conn,m)
                else:
                    m=collect(conn)
        except Exception as exc:
            code=getattr(exc,"errno",None)
            raise SystemExit(f"Snowflake connection or collection failed ({type(exc).__name__}, code {code or 'unavailable'}).") from None
    diagram(m)
    (OUT/"warehouse_schema_summary.md").write_text(report(m),encoding="utf-8")
    if not args.render_saved:
        metadata.write_text(json.dumps(m,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    if args.verify_order_customer:
        print("Order-to-customer join:", "verified" if m["order_customer_check"]["verified"] else "not established")
    print("Wrote architecture PNG and PDF and schema summary to",OUT)


if __name__=="__main__":
    main()
