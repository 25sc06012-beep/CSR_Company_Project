from pathlib import Path

p = Path("app.py")
s = p.read_text(encoding="utf-8")

old = '''        if events:
            event = events[0]
            clicked = event.get("customdata") or event.get("location")

            if isinstance(clicked, (list, tuple)):
                clicked = clicked[0] if clicked else None

            if clicked and clicked in summary and clicked != selected:
                st.session_state["gujarat_selected_district"] = clicked
                st.rerun()
'''

new = '''        if events:
            event = events[0]

            # Different Plotly traces return different click fields.
            clicked = (
                event.get("customdata")
                or event.get("location")
                or event.get("text")
            )

            if isinstance(clicked, (list, tuple)):
                clicked = clicked[0] if clicked else None

            if clicked is not None:
                clicked = str(clicked).strip()

                # Remove percentage text from district labels.
                clicked = clicked.split("<br>")[0].strip()

                # Convert GeoJSON names to MongoDB district names.
                clicked = geo_to_db.get(clicked, clicked)

                if clicked in summary:
                    st.session_state["gujarat_selected_district"] = clicked
                    st.rerun()
'''

if old not in s:
    raise SystemExit("Click-handling block not found. No changes made.")

p.write_text(s.replace(old, new, 1), encoding="utf-8")
print("SUCCESS: District click handling updated.")
