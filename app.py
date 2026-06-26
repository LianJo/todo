"""할 일 관리 앱 (Streamlit).

index.html 버전의 Streamlit 포팅. Streamlit session_state는 새로고침 시 사라지므로
PRD의 "새로고침해도 유지" 요구를 위해 로컬 JSON 파일(todos.json)에 영속화한다.
"""

import json
import os
import uuid
from datetime import datetime

import streamlit as st

# --- Constants ---
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "todos.json")
CATEGORIES = ["work", "personal", "study"]
CATEGORY_LABELS = {"work": "업무", "personal": "개인", "study": "공부"}
CATEGORY_COLORS = {"work": "#2563eb", "personal": "#059669", "study": "#d97706"}


# --- Persistence (file-based, mirrors localStorage in the HTML version) ---
def load_todos():
    try:
        if not os.path.exists(DATA_FILE):
            return []
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return []
        # Normalize each item — tolerate corrupted / legacy-schema entries.
        normalized = []
        for item in data:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            normalized.append(
                {
                    "id": item["id"] if isinstance(item.get("id"), str) else str(uuid.uuid4()),
                    "text": item["text"],
                    "category": item["category"] if item.get("category") in CATEGORIES else "work",
                    "completed": item.get("completed") is True,
                    "createdAt": item["createdAt"]
                    if isinstance(item.get("createdAt"), str)
                    else datetime.now().isoformat(),
                }
            )
        return normalized
    except (OSError, json.JSONDecodeError) as err:
        st.warning(f"Failed to load todos: {err}")
        return []


def save_todos(todos):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(todos, f, ensure_ascii=False, indent=2)
    except OSError as err:
        st.warning(f"Failed to save todos: {err}")


# --- State init ---
def init_state():
    if "todos" not in st.session_state:
        st.session_state.todos = load_todos()
    if "editing_id" not in st.session_state:
        st.session_state.editing_id = None
    if "filter" not in st.session_state:
        st.session_state.filter = "all"


# --- Actions (mutate state, persist, rerun) ---
def add_todo(text, category):
    text = text.strip()
    if not text:  # ignore empty / whitespace-only input
        return
    category = category if category in CATEGORIES else "work"
    st.session_state.todos.append(
        {
            "id": str(uuid.uuid4()),
            "text": text,
            "category": category,
            "completed": False,
            "createdAt": datetime.now().isoformat(),
        }
    )
    # If the new item would be hidden by the active filter, reset to "all".
    if st.session_state.filter not in ("all", category):
        st.session_state.filter = "all"
    save_todos(st.session_state.todos)


def delete_todo(todo_id):
    st.session_state.todos = [t for t in st.session_state.todos if t["id"] != todo_id]
    if st.session_state.editing_id == todo_id:
        st.session_state.editing_id = None
    save_todos(st.session_state.todos)


def toggle_complete(todo_id, value):
    for t in st.session_state.todos:
        if t["id"] == todo_id:
            t["completed"] = bool(value)
            break
    save_todos(st.session_state.todos)


def save_edit(todo_id, new_text, new_category):
    new_text = new_text.strip()
    if not new_text:  # keep edit mode open if text became empty
        return
    for t in st.session_state.todos:
        if t["id"] == todo_id:
            t["text"] = new_text
            t["category"] = new_category if new_category in CATEGORIES else t["category"]
            break
    st.session_state.editing_id = None
    save_todos(st.session_state.todos)


# --- Rendering helpers ---
def visible_todos():
    if st.session_state.filter == "all":
        return st.session_state.todos
    return [t for t in st.session_state.todos if t["category"] == st.session_state.filter]


def render_badge(category):
    color = CATEGORY_COLORS.get(category, "#6b7280")
    label = CATEGORY_LABELS.get(category, category)
    return (
        f"<span style='background:{color}1a;color:{color};"
        f"padding:2px 8px;border-radius:999px;font-size:0.75rem;font-weight:600;'>{label}</span>"
    )


def render_progress():
    todos = st.session_state.todos
    total = len(todos)
    done = sum(1 for t in todos if t["completed"])
    percent = 0 if total == 0 else round(done / total * 100)
    st.progress(percent / 100 if total else 0.0, text=f"진행률 {done}/{total} · {percent}%")


def render_filter():
    options = ["all"] + CATEGORIES
    labels = {"all": "전체", **CATEGORY_LABELS}
    selected = st.radio(
        "필터",
        options,
        index=options.index(st.session_state.filter),
        format_func=lambda c: labels[c],
        horizontal=True,
        label_visibility="collapsed",
    )
    if selected != st.session_state.filter:
        st.session_state.filter = selected
        st.rerun()


def render_list():
    todos = visible_todos()
    if not todos:
        msg = (
            "아직 할 일이 없어요. 위에서 추가해 보세요!"
            if st.session_state.filter == "all"
            else "이 카테고리에 할 일이 없어요."
        )
        st.info(msg)
        return

    for todo in todos:
        if st.session_state.editing_id == todo["id"]:
            # --- Edit mode ---
            c = st.columns([3, 1.2, 0.8, 0.8])
            new_text = c[0].text_input(
                "수정", value=todo["text"], key=f"edit_text_{todo['id']}", label_visibility="collapsed"
            )
            new_cat = c[1].selectbox(
                "카테고리",
                CATEGORIES,
                index=CATEGORIES.index(todo["category"]),
                format_func=lambda x: CATEGORY_LABELS[x],
                key=f"edit_cat_{todo['id']}",
                label_visibility="collapsed",
            )
            if c[2].button("저장", key=f"save_{todo['id']}"):
                save_edit(todo["id"], new_text, new_cat)
                st.rerun()
            if c[3].button("취소", key=f"cancel_{todo['id']}"):
                st.session_state.editing_id = None
                st.rerun()
        else:
            # --- View mode ---
            c = st.columns([0.5, 1, 4, 0.8, 0.8])
            checked = c[0].checkbox(
                "완료", value=todo["completed"], key=f"chk_{todo['id']}", label_visibility="collapsed"
            )
            if checked != todo["completed"]:
                toggle_complete(todo["id"], checked)
                st.rerun()

            c[1].markdown(render_badge(todo["category"]), unsafe_allow_html=True)

            # Strikethrough completed items. st.text avoids markdown interpretation of user input.
            if todo["completed"]:
                c[2].markdown(f"~~{todo['text']}~~")
            else:
                c[2].text(todo["text"])

            if c[3].button("수정", key=f"edit_{todo['id']}"):
                st.session_state.editing_id = todo["id"]
                st.rerun()
            if c[4].button("삭제", key=f"del_{todo['id']}"):
                delete_todo(todo["id"])
                st.rerun()


# --- App ---
def main():
    st.set_page_config(page_title="할 일 관리", page_icon="✅")
    init_state()

    st.title("할 일 관리")

    # Input area
    with st.form("add_form", clear_on_submit=True):
        c = st.columns([3, 1.2, 0.8])
        text = c[0].text_input(
            "할 일", placeholder="할 일을 입력하세요", label_visibility="collapsed"
        )
        category = c[1].selectbox(
            "카테고리",
            CATEGORIES,
            format_func=lambda x: CATEGORY_LABELS[x],
            label_visibility="collapsed",
        )
        submitted = c[2].form_submit_button("추가", use_container_width=True)
    if submitted:
        add_todo(text, category)
        st.rerun()

    render_filter()
    render_progress()
    st.divider()
    render_list()


if __name__ == "__main__":
    main()
