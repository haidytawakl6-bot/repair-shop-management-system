import streamlit as st
from database import init_db
from translations import TEXTS
from operations import (
    get_shop_settings,
    update_shop_settings,
    create_ticket,
    get_all_tickets,
    search_tickets,
    get_customer_history,
    get_ticket_by_code,
    get_ticket_by_id,
    update_ticket_status_and_notes,
    get_spare_parts,
    get_inventory_logs,
    add_spare_part,
    restock_part,
    assign_part_to_ticket,
    get_ticket_parts,
    build_invoice_text,
    build_customer_notification,
)

st.set_page_config(
    page_title="Repair Shop & Service Center Management",
    page_icon="🛠️",
    layout="wide",
)

init_db()

lang = st.sidebar.selectbox("🌐 Language / اللغة", ["English", "العربية"])
t = TEXTS[lang]

settings = get_shop_settings()
shop_name = settings["shop_name"]
currency = settings["currency"]

st.markdown(
    f"""
    <style>
        .main .block-container {{
            direction: {t['dir']};
            text-align: {t['align']};
        }}
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar.expander(t["settings_exp"]):
    with st.form("shop_settings_form"):
        new_shop_name = st.text_input(t["shop_name_lbl"], value=shop_name)
        new_currency = st.selectbox(
            t["currency_lbl"],
            ["$", "EGP", "ج.م", "€", "SAR"],
            index=["$", "EGP", "ج.م", "€", "SAR"].index(currency) if currency in ["$", "EGP", "ج.م", "€", "SAR"] else 0,
        )
        if st.form_submit_button(t["save_settings_btn"]) and new_shop_name.strip():
            update_shop_settings(new_shop_name, new_currency)
            st.success(t["settings_saved"])
            st.rerun()

STATUSES = ["Under Inspection", "In Repair", "Ready for Pickup", "Delivered"]
STATUS_PROGRESS = {
    "Under Inspection": 25,
    "In Repair": 60,
    "Ready for Pickup": 90,
    "Delivered": 100,
}

st.title(f"🛠️ {shop_name}")
st.caption(t["app_caption"])

nav_options = [t["nav_track"], t["nav_new"], t["nav_manage"], t["nav_inventory"]]
menu = st.sidebar.radio(t["nav_title"], nav_options)

if menu == t["nav_track"]:
    st.subheader(t["track_header"])
    code_input = st.text_input(t["enter_code"]).strip()

    if st.button(t["search_btn"], type="primary"):
        if not code_input:
            st.warning(t["warn_code"])
        else:
            ticket = get_ticket_by_code(code_input)
            if not ticket:
                st.error(t["err_not_found"])
            else:
                progress_val = STATUS_PROGRESS.get(ticket["status"], 20)
                display_status = t["statuses"].get(ticket["status"], ticket["status"])
                st.progress(progress_val, text=f"{t['curr_status']}: {display_status} ({progress_val}%)")

                c1, c2, c3 = st.columns(3)
                c1.metric(t["customer"], ticket["customer_name"])
                c2.metric(t["device"], ticket["device_type"])
                c3.metric(t["curr_cost"], f"{currency}{ticket['total_cost']:.2f}")

                st.write(f"**{t['issue_desc']}**", ticket["issue_desc"])
                if ticket.get("technician_notes"):
                    st.info(f"**{t['tech_notes_lbl']}** {ticket['technician_notes']}")

                parts_df = get_ticket_parts(ticket["ticket_id"])
                if not parts_df.empty:
                    st.write(f"**{t['parts_used']}**")
                    st.dataframe(parts_df, use_container_width=True, hide_index=True)

                invoice_txt = build_invoice_text(ticket, parts_df, shop_name=shop_name, currency=currency)
                st.download_button(
                    label=t["download_receipt"],
                    data=invoice_txt,
                    file_name=f"receipt_{ticket['tracking_code']}.txt",
                    mime="text/plain",
                )

elif menu == t["nav_new"]:
    st.subheader(t["new_header"])
    with st.form("new_ticket_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        customer_name = c1.text_input(t["cust_name"])
        phone = c2.text_input(t["phone"])

        c3, c4 = st.columns(2)
        device_type = c3.text_input(t["device_model"])
        initial_cost = c4.number_input(f"{t['init_fee']} ({currency})", min_value=0.0, step=10.0, value=0.0)

        issue_desc = st.text_area(t["issue_input"])
        tech_notes = st.text_area(t["tech_notes_input"])

        if st.form_submit_button(t["create_btn"], type="primary"):
            if not (customer_name.strip() and phone.strip() and device_type.strip() and issue_desc.strip()):
                st.error(t["err_required"])
            else:
                new_code = create_ticket(customer_name, phone, device_type, issue_desc, initial_cost, tech_notes)
                st.success(f"{t['ticket_created']} **{new_code}**")

elif menu == t["nav_manage"]:
    st.subheader(t["manage_header"])

    f_col1, f_col2 = st.columns([1, 2])
    with f_col1:
        filter_choices = [t["all"]] + [t["statuses"][s] for s in STATUSES]
        selected_filter_label = st.selectbox(t["filter_status"], filter_choices)
    with f_col2:
        search_query = st.text_input(t["search_box"])

    tickets_df = search_tickets(search_query) if search_query.strip() else get_all_tickets()
    if selected_filter_label != t["all"] and not tickets_df.empty:
        reverse_status_map = {v: k for k, v in t["statuses"].items()}
        db_status = reverse_status_map.get(selected_filter_label, selected_filter_label)
        tickets_df = tickets_df[tickets_df["status"] == db_status]

    if tickets_df.empty:
        st.info(t["no_tickets"])
    else:
        display_df = tickets_df.copy()
        display_df["status"] = display_df["status"].map(lambda s: t["statuses"].get(s, s))
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        st.divider()
        st.subheader(t["update_section"])

        ticket_options = {
            f"{row['tracking_code']} - {row['customer_name']} ({row['device_type']}) [{t['statuses'].get(row['status'], row['status'])}]": int(row["ticket_id"])
            for _, row in tickets_df.iterrows()
        }
        selected_label = st.selectbox(t["select_ticket"], list(ticket_options.keys()))
        selected_ticket_id = ticket_options[selected_label]
        selected_ticket = get_ticket_by_id(selected_ticket_id)

        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown(f"#### {t['update_status_h']}")
            current_status = selected_ticket["status"]
            status_labels = [t["statuses"][s] for s in STATUSES]
            current_idx = STATUSES.index(current_status) if current_status in STATUSES else 0
            new_status_label = st.selectbox(t["new_status"], status_labels, index=current_idx)
            new_status_db = STATUSES[status_labels.index(new_status_label)]
            edited_notes = st.text_area(t["tech_notes_edit"], value=selected_ticket.get("technician_notes") or "")

            if st.button(t["save_status_btn"]):
                update_ticket_status_and_notes(selected_ticket_id, new_status_db, edited_notes)
                st.success(t["status_updated"])
                st.rerun()

        with col_b:
            st.markdown(f"#### {t['assign_part_h']}")
            parts_df = get_spare_parts()
            if parts_df.empty:
                st.warning(t["inv_empty"])
            else:
                part_options = {
                    f"{row['part_name']} ({row['stock_qty']} | {currency}{row['unit_price']:.0f})": int(row["part_id"])
                    for _, row in parts_df.iterrows()
                }
                selected_part_label = st.selectbox(t["select_part"], list(part_options.keys()))
                qty_used = st.number_input(t["qty_used"], min_value=1, max_value=20, value=1, step=1)
                if st.button(t["deduct_btn"]):
                    ok, msg = assign_part_to_ticket(selected_ticket_id, part_options[selected_part_label], qty_used)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        st.divider()
        st.markdown(f"#### {t['notify_h']}")
        status_display = t["statuses"].get(selected_ticket["status"], selected_ticket["status"])
        notif_msg, wa_url = build_customer_notification(
            selected_ticket,
            shop_name=shop_name,
            currency=currency,
            lang=lang,
            status_label=status_display,
        )
        st.code(notif_msg, language=None)
        if wa_url:
            st.link_button(t["wa_link_lbl"], wa_url)

        parts_for_ticket = get_ticket_parts(selected_ticket_id)
        invoice_txt = build_invoice_text(selected_ticket, parts_for_ticket, shop_name=shop_name, currency=currency)
        st.download_button(
            label=f"{t['download_receipt']} ({selected_ticket['tracking_code']})",
            data=invoice_txt,
            file_name=f"receipt_{selected_ticket['tracking_code']}.txt",
            mime="text/plain",
        )

        st.divider()
        st.markdown(f"#### {t['cust_history']}")
        history_df = get_customer_history(selected_ticket["phone"], selected_ticket["customer_name"])
        if not history_df.empty:
            history_df["status"] = history_df["status"].map(lambda s: t["statuses"].get(s, s))
        st.dataframe(history_df, use_container_width=True, hide_index=True)

elif menu == t["nav_inventory"]:
    st.subheader(t["inv_header"])
    tickets_df = get_all_tickets()
    parts_df = get_spare_parts()
    logs_df = get_inventory_logs()

    low_stock_df = parts_df[parts_df["stock_qty"] <= 3] if not parts_df.empty else parts_df
    low_stock_count = int(len(low_stock_df)) if not parts_df.empty else 0
    active_repairs = int(tickets_df["status"].isin(["Under Inspection", "In Repair"]).sum()) if not tickets_df.empty else 0
    delivered_revenue = (
        float(tickets_df.loc[tickets_df["status"] == "Delivered", "total_cost"].sum())
        if not tickets_df.empty
        else 0.0
    )
    inventory_value = (
        float((parts_df["stock_qty"] * parts_df["unit_price"]).sum())
        if not parts_df.empty
        else 0.0
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(t["active_repairs"], active_repairs)
    m2.metric(t["delivered_rev"], f"{currency}{delivered_revenue:.2f}")
    m3.metric(t["inv_value"], f"{currency}{inventory_value:.2f}")
    m4.metric(t["low_stock"], low_stock_count)

    if not parts_df.empty and not low_stock_df.empty:
        alert_items = ", ".join(f"{r['part_name']} ({r['stock_qty']})" for _, r in low_stock_df.iterrows())
        st.warning(f"⚠️ {t['low_stock_alert']} {alert_items}")

    st.divider()
    col1, col2 = st.columns([1.3, 1])

    with col1:
        st.markdown(f"### {t['parts_table_h']}")
        if not parts_df.empty:
            st.dataframe(parts_df, use_container_width=True, hide_index=True)

    with col2:
        st.markdown(f"### {t['chart_h']}")
        if not tickets_df.empty:
            chart_series = tickets_df["status"].map(lambda s: t["statuses"].get(s, s)).value_counts()
            st.bar_chart(chart_series)

    st.divider()
    st.markdown(f"### {t['logs_h']}")
    if not logs_df.empty:
        st.dataframe(logs_df, use_container_width=True, hide_index=True)

    st.markdown(f"### {t['export_h']}")
    ex1, ex2, ex3 = st.columns(3)
    with ex1:
        if not tickets_df.empty:
            st.download_button(
                label=t["export_tickets"],
                data=tickets_df.to_csv(index=False).encode("utf-8"),
                file_name="repair_tickets.csv",
                mime="text/csv",
            )
    with ex2:
        if not parts_df.empty:
            st.download_button(
                label=t["export_inv"],
                data=parts_df.to_csv(index=False).encode("utf-8"),
                file_name="spare_parts_inventory.csv",
                mime="text/csv",
            )
    with ex3:
        if not logs_df.empty:
            st.download_button(
                label=t["export_logs"],
                data=logs_df.to_csv(index=False).encode("utf-8"),
                file_name="inventory_audit_log.csv",
                mime="text/csv",
            )

    st.divider()
    c_add, c_restock = st.columns(2)

    with c_add:
        st.markdown(f"### {t['add_part_h']}")
        with st.form("add_part_form", clear_on_submit=True):
            p_name = st.text_input(t["part_name"])
            p_qty = st.number_input(t["init_stock"], min_value=0, value=5, step=1)
            p_price = st.number_input(f"{t['unit_price']} ({currency})", min_value=0.0, value=50.0, step=5.0)
            if st.form_submit_button(t["add_part_btn"]):
                if not p_name.strip():
                    st.error(t["err_part_name"])
                else:
                    try:
                        add_spare_part(p_name, p_qty, p_price)
                        st.success(t["part_added"])
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

    with c_restock:
        st.markdown(f"### {t['restock_h']}")
        if not parts_df.empty:
            with st.form("restock_form", clear_on_submit=True):
                r_options = {
                    f"{row['part_name']} ({row['stock_qty']})": int(row["part_id"])
                    for _, row in parts_df.iterrows()
                }
                r_label = st.selectbox(t["select_part"], list(r_options.keys()))
                add_q = st.number_input(t["qty_add"], min_value=1, value=5, step=1)
                if st.form_submit_button(t["update_stock_btn"]):
                    restock_part(r_options[r_label], add_q)
                    st.success(t["stock_updated"])
                    st.rerun()