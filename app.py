            ("Production delays", int(production["Production_Risk"].isin(["Delayed", "Material Shortage"]).sum()) if not production.empty else None)
        ]
        cols = st.columns(3)
        for i, (label, value) in enumerate(operational):
            with cols[i % 3]:
                if value is None:
                    st.info(f"{label}: Data unavailable")
                elif value > 0:
                    st.markdown(f"<div style='background:#FDE8E7;border-left:5px solid {RED};padding:12px;border-radius:10px;margin:4px 0 10px 0;color:#8F1717'><b>{label}</b><br><span style='font-size:25px;font-weight:800'>{value}</span> <span>risk record(s)</span></div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div style='background:#E4F5E9;border-left:5px solid {GREEN};padding:12px;border-radius:10px;margin:4px 0 10px 0;color:#176B35'><b>{label}</b><br><span style='font-size:25px;font-weight:800'>0</span> <span>risk record(s)</span></div>", unsafe_allow_html=True)

        # Portfolio-level charts
        st.divider()
        st.subheader("Integrated Risk & Performance Overview")
        ch1, ch2 = st.columns([1, 1.35])
        with ch1:
            if not alerts.empty:
                priority_counts = alerts["Priority"].value_counts().reindex(["Critical", "High", "Medium", "Low", "Unclassified"], fill_value=0).reset_index()
                priority_counts.columns = ["Priority", "Records"]
                fig = px.pie(priority_counts, names="Priority", values="Records", hole=.62,
                             color="Priority", color_discrete_map={"Critical":"#7F0000","High":RED,"Medium":AMBER,"Low":GREEN,"Unclassified":"#78909C"})
                fig.update_traces(textposition="inside", textinfo="percent+label", marker=dict(line=dict(color="white", width=2)))
                fig.update_layout(title="Priority Distribution", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(t=55,b=10,l=10,r=10), legend_title_text="")
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Priority chart will appear when mapped records are available.")
        with ch2:
            if not alerts.empty:
                area_counts = alerts.groupby(["Area", "Priority"]).size().reset_index(name="Records")
                fig = px.bar(area_counts, x="Area", y="Records", color="Priority", barmode="stack",
                             color_discrete_map={"Critical":"#7F0000","High":RED,"Medium":AMBER,"Low":GREEN,"Unclassified":"#78909C"},
                             title="Risk and Healthy Records by Functional Area")
                fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="white", margin=dict(t=55,b=10,l=10,r=10), xaxis_title="", yaxis_title="Records", legend_title_text="Priority")
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Area comparison will appear when mapped records are available.")

        # Detailed seven visualisations
        st.divider(); st.subheader("PLM–ERP Intelligence Modules")
        c1, c2 = st.columns(2)
        with c1: show_chart(bom, "BOM_Status", "1. EBOM–MBOM Matching")
        with c2: show_chart(inventory, "Inventory_Risk", "2. Inventory Stock Position")
        c3, c4 = st.columns(2)
        with c3: show_chart(mrp, "MRP_Status", "3. MRP Material Shortages")
        with c4: show_chart(purchase, "Delivery_Risk", "4. Purchase Order Delivery Risk")
        c5, c6 = st.columns(2)
        with c5: show_chart(eco, "ECO_Impact", "5. Engineering Change Impact")
        with c6: show_chart(supplier, "Supplier_Risk", "6. Supplier Performance")
        show_chart(production, "Production_Risk", "7. Production Schedule Risk")

        # Priority queue with explicit colour coding
        st.divider(); st.subheader("Priority Action Queue")
        if alerts.empty:
            st.info("No mapped status records are available for the priority queue.")
        else:
            priority_order = pd.Categorical(alerts["Priority"], categories=["Critical", "High", "Medium", "Low", "Unclassified"], ordered=True)
            priority_view = alerts.assign(_sort=priority_order).sort_values("_sort").drop(columns="_sort")
            priority_view = priority_view[priority_view["Priority"].isin(["Critical", "High", "Medium"])].head(100)
            if priority_view.empty:
                st.success("No critical, high or medium priority actions are currently flagged.")
            else:
                st.dataframe(priority_view.style.applymap(_cell_status_style), use_container_width=True, hide_index=True)
                st.caption("Priority is assigned from the status fields available in the uploaded workbooks. Missing values are not treated as healthy.")

        # Expandable detailed source tables
        st.divider(); st.subheader("Detailed Analysis Records")
        with st.expander("BOM Comparison"): show_table(bom, "EBOM–MBOM")
        with st.expander("Inventory Details"): show_table(inventory, "Inventory")
        with st.expander("MRP Details"): show_table(mrp, "MRP")
        with st.expander("Purchase Order Details"): show_table(purchase, "Purchase Orders")
        with st.expander("ECO Impact Details"): show_table(eco, "ECO Impact")
        with st.expander("Supplier Details"): show_table(supplier, "Supplier Performance")
        with st.expander("Production Details"): show_table(production, "Production")

# ============================================================
# INDIVIDUAL ANALYSIS PAGES
# ============================================================
elif page in ["BOM Comparison", "Inventory Risk", "MRP Analysis", "Purchase Order Risk", "ECO Impact", "Supplier Performance", "Production Risk"]:
    if data is None:
        st.warning("Upload and process workbooks first.")
    elif page == "BOM Comparison":
        show_table(bom, "EBOM–MBOM Comparison"); show_chart(bom, "BOM_Status", "BOM Status")
    elif page == "Inventory Risk":
        show_table(inventory, "Inventory Risk Details"); show_chart(inventory, "Inventory_Risk", "Inventory Stock Position")
        if not inventory.empty:
            st.caption("The supplied ERPNext inventory export has no reorder-level or safety-stock column. The dashboard therefore flags non-positive projected stock as stockout risk instead of inventing a reorder threshold.")
    elif page == "MRP Analysis":
        show_table(mrp, "MRP Material Requirements")
        if not mrp.empty:
            metric([("Total Shortage Qty", round(mrp["Shortage_Qty"].sum(), 2)), ("Shortage Records", int(mrp["MRP_Status"].isin(["Shortage", "Critical Shortage"]).sum())), ("Covered Records", int((mrp["MRP_Status"] == "Covered").sum()))])
            show_chart(mrp, "MRP_Status", "MRP Status")
    elif page == "Purchase Order Risk":
        show_table(purchase, "Purchase Orders"); show_chart(purchase, "Delivery_Risk", "Delivery Risk")
    elif page == "ECO Impact":
        show_table(eco, "Engineering Change Impact"); show_chart(eco, "ECO_Impact", "ECO Impact")
    elif page == "Supplier Performance":
        show_table(supplier, "Supplier Performance Records"); show_chart(supplier, "Supplier_Risk", "Supplier Risk")
    elif page == "Production Risk":
        show_table(production, "Production Schedule Risk"); show_chart(production, "Production_Risk", "Production Risk")

# ============================================================
# DATA EXPLORER
# ============================================================
elif page == "Data Explorer":
    st.header("Data Explorer")
    if data is None:
        st.warning("Upload workbooks first.")
    else:
        source = st.selectbox("Select mapped data sheet", list(data.keys()))
        df = data[source]
        show_table(df, source)
        if not df.empty:
            st.download_button("Download CSV", data=df.to_csv(index=False).encode("utf-8"), file_name=f"{source}.csv", mime="text/csv")

# ============================================================
# SAVED REPORTS & HISTORY
# ============================================================
elif page == "Saved Reports & History":
    st.header("Saved Reports & History")
    try:
        reports = get_reports()
        if not reports:
            st.info("No saved reports available.")
        else:
            report_df = pd.DataFrame(reports, columns=["Report ID", "Created At", "PLM Workbook", "ERP Workbook"])
            st.dataframe(report_df, use_container_width=True, hide_index=True)
            selected_id = st.selectbox("Select report", [r[0] for r in reports])
            row = load_report(selected_id)
            if row:
                st.write("Created:", row[1]); st.write("PLM file:", row[2]); st.write("ERP file:", row[3])
                try:
                    saved_metrics = json.loads(row[4] or "{}")
                    saved_tables = json.loads(row[5] or "{}")
                    st.subheader("Saved KPIs"); metric(list(saved_metrics.items()))
                    st.subheader("Saved Tables")
                    for name, records in saved_tables.items():
                        with st.expander(name): st.dataframe(pd.DataFrame(records), use_container_width=True)
                except Exception as exc:
                    st.error(f"Could not read report: {exc}")
                c1, c2 = st.columns(2)
                with c1:
                    if row[6]: st.download_button("Download PLM Workbook", data=row[6], file_name=row[2])
                with c2:
                    if row[7]: st.download_button("Download ERP Workbook", data=row[7], file_name=row[3])
                if st.checkbox("Confirm report deletion"):
                    if st.button("Delete Report"):
                        delete_report(selected_id); st.success("Report deleted."); st.rerun()
    except Exception as exc:
        st.error(f"Report history error: {exc}")

# ============================================================
# FOOTER
# ============================================================
st.markdown("""
<div class="footer">PLM–ERP Intelligence Dashboard | Developed by TEJESHWNI KALEKAR</div>
""", unsafe_allow_html=True)
