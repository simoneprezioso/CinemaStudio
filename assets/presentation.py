import inspect
import json
from pathlib import Path
import re
from textwrap import dedent

import altair as alt
import pandas as pd
import streamlit as st

from admin import Admin, admin_menu
from client import Client, book_tickets, client_menu, ticket_price
from concurrency_demo import sequence_diagram
from entity_diagram import entity_diagram


CORE = Path(__file__).resolve().parents[1] / "core"
ASSETS = Path(__file__).resolve().parent / "static"
PAGES = (
    "ER Model",
    "Database Creation & Sample Data",
    "SQL Queries",
    "Client & Administrator Features",
    "Booking Transaction",
    "Concurrency Test",
    "Administrator Analytics",
    "Demo",
)
LIVE_APP = len(PAGES) - 1
PAGE_KEY = "presentation_section"
QUERY_NOTES = {
    "Search screenings": (
        "**LIKE** matches any title containing “Inception”.",
        "**JOIN** connects each film to its showtimes, languages and rooms.",
        "**ORDER BY** lists the earliest screening first.",
    ),
    "Client purchase history": (
        "**The `?` parameter** selects one client’s purchases. This example uses client 1.",
        "**LEFT JOIN** keeps purchases without a saved payment method. **CASE** labels them as cash.",
    ),
    "Revenue by movie": (
        "**GROUP BY** combines all screenings of the same film.",
        "**COUNT** counts purchases, while **SUM** adds up their value.",
        "**LEFT JOIN** keeps films with zero sales in the report.",
    ),
    "Remaining capacity": (
        "**Available seats** equal room capacity minus tickets sold for that screening.",
        "**CASE** returns full capacity when the screening has no sales.",
        "**Fewest seats first** puts Room 99 at the top with just one seat left.",
    ),
    "Clients who bought more than one ticket": (
        "**SUM** totals tickets and spending across each client’s purchases.",
        "**HAVING** keeps clients with at least two tickets, even from a single purchase.",
        "**ORDER BY** ranks clients by total spending, highest first.",
    ),
}


def current_section():
    if PAGE_KEY not in st.session_state:
        go_to(LIVE_APP if "trial" in st.session_state else 0)
    with st.sidebar:
        st.markdown("### Presentation")
        return st.radio(
            "Presentation section", range(len(PAGES)), index=None, key=PAGE_KEY,
            format_func=lambda index: f"{index + 1}. {PAGES[index]}",
            label_visibility="collapsed",
        )


def go_to(section):
    st.session_state[PAGE_KEY] = section


def sample_data():
    return json.loads(Path(__file__).with_name("presentation_sample.json").read_text(encoding="utf-8"))


def sample_table(result):
    st.dataframe(pd.DataFrame(result["rows"], columns=result["columns"]), hide_index=True)


def query_source():
    source = (CORE / "queries.sql").read_text(encoding="utf-8")
    return re.split(r"(?m)^-- QUERY \d+: ", source)[1:]


ENTITIES = {
    "Users": {
        "Primary key": "`user_id`",
        "Attributes": "`name`, `email`, `password`, `address`, `account_role`",
        "Constraints": "Each email is unique. Clients must provide an address.",
        "Relationships": "**ISA** — Each user has one role, either Client or Administrator. "
                         "Both subtypes inherit the same user ID and account details.",
    },
    "Client": {
        "Primary key": "`user_id` inherited from Users",
        "Attributes": "Inherits name, email, password and address. The role is `client`.",
        "Foreign key": "`(user_id, account_role)` → Users",
        "Relationships": "**ISA** — Each client is one user.\n\n"
                         "**Registers** — A client can save 0 or more payment methods.\n\n"
                         "**Does** — A client can make 0 or more ticket purchases.",
    },
    "Administrator": {
        "Primary key": "`user_id` inherited from Users",
        "Attributes": "Inherits name, email, password and optional address. The role is `admin`.",
        "Foreign key": "`(user_id, account_role)` → Users",
        "Relationships": "**ISA** — Each administrator is one user. The shared ID and role "
                         "ensure that only an account with the admin role can belong to this subtype.",
    },
    "Payment Method": {
        "Primary key": "`p_method_id`",
        "Attributes": "`payment_type`, `card_number`, `billing_address` (optional), `expiring_date`",
        "Foreign key": "`client_id` → Client.`user_id`",
        "Relationships": "**Registers** — Each saved method belongs to exactly one client.\n\n"
                         "**Used for** — A method can pay for 0 or more purchases by its owner. "
                         "Each purchase can use at most one saved method.",
    },
    "Ticket Purchase": {
        "Primary key": "`purchase_id`",
        "Attributes": "`ticket_sold` counts tickets in this purchase. `tot_amount` records the total in euros.",
        "Foreign keys": "`client_id` → Client\n\n"
                        "`(room_id, screening_date, screening_time)` → Schedule\n\n"
                        "`(p_method_id, client_id)` → Payment_Method",
        "Relationships": "**Does** — Exactly one client makes each purchase.\n\n"
                         "**Based on** — All tickets in the purchase are for one screening.\n\n"
                         "**Used for** — The buyer can use one saved method or pay cash "
                         "(`p_method_id` is `NULL`).",
    },
    "Movies": {
        "Primary key": "`movie_id`",
        "Attributes": "`title`, `release_date`, `running_time`, `description`, `original_language`",
        "Multivalued attributes": "Each film can have several genres and available languages. "
                                  "MySQL stores them in `Movie_Genres` and `Movie_Languages`.",
        "Relationships": "**Shown** — A movie can have 0 or more screenings. Each screening shows "
                         "one movie in one of its available languages.",
    },
    "Theaters": {
        "Primary key": "`room_id`",
        "Attributes": "`max_capacity`, `is_3D`, `premium_sound`",
        "Constraints": "Capacity must be positive. The room’s capacity limits ticket sales for each screening.",
        "Relationships": "**Manage** — A theater can host 0 or more screenings. Each screening "
                         "belongs to exactly one theater, whose ID forms part of the screening key.",
    },
    "Schedule": {
        "Primary key": "`(room_id, screening_date, screening_time)`",
        "Attributes": "`screening_date` and `screening_time` identify a screening within its room.",
        "Foreign keys": "`room_id` → Theaters\n\n`(movie_id, movie_language)` → Movie_Languages",
        "Relationships": "**Manage** — Schedule is a weak entity. It depends on one theater for its identity.\n\n"
                         "**Shown** — Each screening shows one movie. The relationship records "
                         "the selected language in `movie_language`.\n\n"
                         "**Based on** — A screening can have 0 or more ticket purchases.",
    },
}


def er_model():
    st.image((ASSETS / "er-model.svg").read_text(encoding="utf-8"), width="stretch")
    st.divider()
    st.title("Main Entities")
    selected = st.selectbox("Entity", list(ENTITIES))
    st.image(entity_diagram(selected), width="stretch")
    details, relationships = st.columns(2, gap="large")
    for label, description in ENTITIES[selected].items():
        column = relationships if label == "Relationships" else details
        column.markdown(f"**{label}**")
        column.markdown(description)

    st.divider()
    st.title("SQL Schema")
    schema = (CORE / "schema.sql").read_text(encoding="utf-8")
    tables = {
        match[1]: match[0]
        for match in re.finditer(r"^CREATE TABLE (\w+)\s*\(.*?^\)[^;]*;", schema, re.M | re.S)
    }
    table = st.selectbox("Table", [*tables, "Full schema"])
    st.code(tables.get(table, schema), language="sql", wrap_lines=True)


def data_setup():
    sample = sample_data()
    counts = sample["counts"]
    for items in (("Movies", "Theaters", "Screenings"), ("Clients", "Payment methods", "Purchases")):
        for column, item in zip(st.columns(len(items)), items):
            column.metric(item, counts[item], border=True)
    st.caption("Sample data loaded into a clean MySQL database, with one administrator account.")
    previews = sample["previews"]
    for tab, label in zip(st.tabs(list(previews)), previews):
        with tab:
            sample_table(previews[label])


def sql_queries():
    titles = list(QUERY_NOTES)
    selected = st.selectbox("Query", titles)
    index = titles.index(selected)
    summary, _, sql = query_source()[index].partition("\n")
    sql = re.sub(r"^(?:--[^\n]*\n)+", "", sql)
    st.code(sql.strip(), language="sql")
    st.write(summary)
    st.subheader("Result")
    st.caption("Recorded from the original sample database.")
    sample_table(sample_data()["queries"][index])
    st.markdown("\n".join(f"- {note}" for note in QUERY_NOTES[selected]))


def role_code(role, menu, query_names):
    module = inspect.getmodule(role)
    functions = {name: method for name, method in vars(role).items() if inspect.isfunction(method)}
    functions[menu.__name__] = menu
    source = [inspect.getsource(role).rstrip(), inspect.getsource(menu).rstrip()]
    queries = {}
    for name in query_names:
        query = getattr(module, name)
        if inspect.isfunction(query):
            functions[name] = query
            snippet = inspect.getsource(query)
        else:
            snippet = f'{name} = """{query}"""'
            queries[name] = snippet
        source.append(snippet.rstrip())
    st.code("\n\n\n".join(source), language="python", height=660)
    st.divider()
    function = st.selectbox("Function", list(functions), key=f"function-{role.__name__}")
    st.code(dedent(inspect.getsource(functions[function])), language="python", wrap_lines=True)
    selected_query = st.selectbox("Query", list(queries), key=f"query-{role.__name__}")
    st.code(queries[selected_query], language="python", wrap_lines=True)


def client_and_admin():
    main, database, client, admin = st.tabs(["Main", "Database", "Client", "Admin"])
    with main:
        st.markdown("**main.py** signs the user in, opens the menu for their role and closes the connection on exit.")
        st.code((CORE / "src" / "main.py").read_text(encoding="utf-8"), language="python")
    with database:
        st.markdown("**database.py** connects to MySQL, checks the login credentials and retrieves the user’s role.")
        source = (CORE / "src" / "database.py").read_text(encoding="utf-8")
        st.code(source, language="python")
    with client:
        st.markdown("**Client** lets users search screenings, buy tickets, review purchases and manage payment methods.")
        role_code(Client, client_menu, (
            "src_mov_screens_query", "prev_purch_query", "view_pay_met_query",
            "del_pay_met_query", "add_pay_met_query",
        ))
    with admin:
        st.markdown("**Admin** lets administrators schedule screenings, check capacity and review revenue by movie.")
        role_code(Admin, admin_menu, ("screen_sched_query", "remain_cap_query"))


def booking_transaction():
    st.image((ASSETS / "ticket-purchase.svg").read_text(encoding="utf-8"), width="stretch")
    st.divider()
    functions = {
        "Client.buy_tickets()": Client.buy_tickets,
        "book_tickets()": book_tickets,
        "ticket_price()": ticket_price,
    }
    selected = st.selectbox("Function", list(functions), key="booking-function")
    st.code(dedent(inspect.getsource(functions[selected])), language="python", wrap_lines=True)


def trial_accounts():
    carla, yara = st.columns(2)
    for column, name, email, password in (
        (carla, "Carla Direnzo", "carla.direnzo@email.it", "Girasole84"),
        (yara, "Yara Messina", "yara.messina@email.it", "Mareblu27"),
    ):
        with column.container(border=True):
            st.markdown(f"**{name}**")
            st.markdown(f"Email  `{email}`  \nPassword  `{password}`")


def concurrency_test():
    st.subheader("Dune: Part Two · Room 99 · 9 of 10 seats sold")
    trial_accounts()
    st.image((ASSETS / "booking.svg").read_text(encoding="utf-8"), width="stretch")
    st.html(ASSETS / "open-trial.html", unsafe_allow_javascript=True)

    st.divider()
    st.subheader("Without Lock vs With Lock")
    st.caption("Illustrated execution order. Carla goes first here. Either client can win the live test.")
    for tab, locked in zip(st.tabs(["Without Lock", "With Lock"]), (False, True)):
        with tab:
            if locked:
                st.markdown("**:green[10 / 10 sold]** · Yara waits for Carla’s commit, then reads the updated seat count.")
            else:
                st.markdown("**:red[11 / 10 sold]** · Both clients can see the same last seat before either purchase commits.")
            st.image(sequence_diagram(locked), width="stretch")


def analytics():
    result = sample_data()["queries"][2]
    data = pd.DataFrame(result["rows"], columns=["Movie", "Purchases", "Revenue (€)"])
    st.caption("Revenue from the original sample database. Open Sales by film in the live administrator panel for current totals.")
    st.metric("Total sample revenue", f"€{data['Revenue (€)'].sum():,.2f}", border=True)
    chart = alt.Chart(data).mark_bar().encode(
        x=alt.X("Revenue (€):Q", scale=alt.Scale(domainMin=0)),
        y=alt.Y("Movie:N", sort="-x"),
        tooltip=["Movie:N", alt.Tooltip("Revenue (€):Q", format=",.2f")],
    )
    st.altair_chart(chart, width="stretch")
    st.dataframe(data, hide_index=True)
    with st.expander("SQL behind the report"):
        st.code(query_source()[2].partition("\n")[2].strip(), language="sql")


def render_section(section):
    content = (er_model, data_setup, sql_queries, client_and_admin, booking_transaction,
               concurrency_test, analytics)
    with st.container(key="presentation-slide"):
        st.caption(f"FINAL PRESENTATION · {section + 1} / {len(PAGES)}")
        st.title(PAGES[section])
        content[section]()
        if section:
            st.divider()
        previous, following = st.columns(2)
        if section:
            previous.button("Previous", icon=":material/arrow_back:", on_click=go_to, args=(section - 1,))
        with following:
            with st.container(horizontal=True, horizontal_alignment="right"):
                st.button(
                    "Open live web app" if section + 1 == LIVE_APP else "Next",
                    icon=":material/arrow_forward:", type="primary",
                    on_click=go_to, args=(section + 1,),
                )
