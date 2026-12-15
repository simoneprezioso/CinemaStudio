"""Draw the selected entity and its immediate neighbors in ER notation."""

from html import escape


USER_FIELDS = ("user_id", "name", "email", "password", "address", "account_role")
ATTRIBUTES = {
    "Users": USER_FIELDS,
    "Client": USER_FIELDS,
    "Administrator": USER_FIELDS,
    "Payment Method": ("p_method_id", "payment_type", "card_number", "billing_address", "expiring_date"),
    "Ticket Purchase": ("purchase_id", "ticket_sold", "tot_amount"),
    "Movies": ("movie_id", "title", "release_date", "running_time", "description",
               "original_language", "genre", "available_language"),
    "Theaters": ("room_id", "max_capacity", "is_3D", "premium_sound"),
    "Schedule": ("room_id", "screening_date", "screening_time"),
}

# Each relationship is drawn from either endpoint, with its own cardinality.
LINKS = (
    ("Client", "", "ISA", "", "Users"),
    ("Administrator", "", "ISA", "", "Users"),
    ("Client", "(0, n)", "registers", "(1, 1)", "Payment Method"),
    ("Client", "(0, n)", "does", "(1, 1)", "Ticket Purchase"),
    ("Payment Method", "(0, n)", "used for", "(0, 1)", "Ticket Purchase"),
    ("Theaters", "(0, n)", "manage", "(1, 1)", "Schedule"),
    ("Movies", "(0, n)", "shown", "(1, 1)", "Schedule"),
    ("Schedule", "(0, n)", "based on", "(1, 1)", "Ticket Purchase"),
)


def neighbors(entity):
    for left, left_count, relation, right_count, right in LINKS:
        if entity == left:
            yield left_count, relation, right_count, right
        elif entity == right:
            yield right_count, relation, left_count, left


def label(x, y, value, size=17, color="#141814"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" stroke="none" '
            f'text-anchor="middle" dominant-baseline="central">{escape(value)}</text>')


def entity_box(x, y, name, selected=False):
    outline = 3 if selected else 1.5
    box = (f'<rect x="{x-103}" y="{y-32}" width="206" height="64" '
           f'fill="#fff1c9" stroke-width="{outline}"/>')
    if name == "Schedule":
        box += f'<rect x="{x-97}" y="{y-26}" width="194" height="52" fill="none"/>'
    return box + label(x, y, name, 21 if selected else 18)


def entity_diagram(entity):
    fields = ATTRIBUTES[entity]
    links = list(neighbors(entity))
    height = max(270, len(fields) * 55 + 36, len(links) * 136)
    mid = height // 2
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="{height}" '
        f'viewBox="0 0 1160 {height}" font-family="Arial, sans-serif">',
        f'<title>{escape(entity)} — attributes and relationships</title>',
        '<rect width="100%" height="100%" fill="white" rx="12"/>',
        '<g stroke="#191d19" stroke-width="1.5" fill="none">',
    ]
    for index, field in enumerate(fields):
        y = mid + (index - (len(fields) - 1) / 2) * 55
        key = index == 0 or entity == "Schedule"
        fill = "#141814" if key else "#d7ead5"
        parts.append(f'<path d="M140 {y} H294 L370 {mid}"/>')
        parts.append(f'<ellipse cx="140" cy="{y}" rx="115" ry="23" fill="{fill}"/>')
        if field in ("genre", "available_language"):
            parts.append(f'<ellipse cx="140" cy="{y}" rx="108" ry="19"/>')
        parts.append(label(140, y, field, color="white" if key else "#141814"))

    for index, (own, relation, other, name) in enumerate(links):
        y = mid + (index - (len(links) - 1) / 2) * 136
        parts.append(f'<path d="M530 {mid} H580 V{y} H945"/>')
        if relation == "ISA":
            direction = -1 if entity == "Users" else 1
            parts.append(f'<path d="M{758+direction*48} {y} l{-direction*96} -36 v72 Z" fill="#141814"/>')
            parts.append(label(758-direction*17, y, relation, 16, "white"))
        else:
            parts.append(f'<path d="M758 {y-38} l88 38 -88 38 -88 -38 Z" fill="#ead4e2"/>')
            if relation == "manage":
                parts.append(f'<path d="M758 {y-31} l72 31 -72 31 -72 -31 Z"/>')
            if relation == "shown":
                parts.append(f'<path d="M758 {y+38} v16"/>')
                parts.append(f'<ellipse cx="758" cy="{y+74}" rx="99" ry="20" fill="#d7ead5"/>')
                parts.append(label(758, y+74, "movie_language", 16))
            parts.extend([label(758, y, relation), label(623, y-15, own, 16),
                          label(890, y-15, other, 16)])
        parts.append(entity_box(1028, y, name))
    parts.append(entity_box(435, mid, entity, selected=True))
    parts.append("</g></svg>")
    return "".join(parts)
