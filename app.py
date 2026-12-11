# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================
if page == "Executive Dashboard":
    st.header("Executive Dashboard")
    st.caption("A live overview of engineering, material, procurement, supplier and production health.")
    if data is None:
        st.warning("Upload and process the PLM and ERP workbooks first.")
        st.info("Go to **Upload PLM & ERP Data** in the navigation menu. The dashboard uses two workbook uploads only.")
    else:
        st.caption(f"PLM: {st.session_state.plm_filename}  |  ERP: {st.session_state.erp_filename}")

        # Build a unified alert register. Only actual risk statuses are counted as risks.
        alert_frames = []
        def add_alerts(frame, area, status_col, red_values, amber_values=None, id_candidates=None):
            if frame is None or frame.empty or status_col not in frame.columns:
                return
            id_col = find_column(frame, id_candidates or ["item_code", "Component_ID", "Child Part Number", "name", "work_order", "po_no", "supplier"])
            temp = pd.DataFrame()
            temp["Area"] = area
            temp["Record"] = frame[id_col].astype(str) if id_col else [f"Record {i+1}" for i in range(len(frame))]
            temp["Status"] = frame[status_col].fillna("Data Missing").astype(str)
            temp["Priority"] = "Low"
            temp.loc[temp["Status"].isin(amber_values or []), "Priority"] = "Medium"
            temp.loc[temp["Status"].isin(red_values), "Priority"] = "High"
            temp.loc[temp["Status"].str.contains("critical", case=False, na=False), "Priority"] = "Critical"
            temp.loc[temp["Status"].str.contains("missing|unknown", case=False, na=False), "Priority"] = "Unclassified"
            alert_frames.append(temp)

        add_alerts(bom, "BOM", "BOM_Status", ["Mismatch"])
        add_alerts(inventory, "Inventory", "Inventory_Risk", ["Stockout Risk"], ["Data Missing"])
        add_alerts(mrp, "MRP", "MRP_Status", ["Shortage", "Critical Shortage"])
        add_alerts(purchase, "Purchase Orders", "Delivery_Risk", ["Delayed", "Critical Delay", "Overdue"], ["Open", "Date Missing"])
        add_alerts(eco, "Engineering Change", "ECO_Impact", ["Review Required"], ["Change Detected", "Data Missing"])
        add_alerts(supplier, "Supplier", "Supplier_Risk", ["High Risk"], ["Medium Risk", "Performance Data Missing"])
        add_alerts(production, "Production", "Production_Risk", ["Delayed", "Material Shortage"], ["Not Started", "Date Missing"])
        alerts = pd.concat(alert_frames, ignore_index=True) if alert_frames else pd.DataFrame(columns=["Area", "Record", "Status", "Priority"])
        risk_count = int(alerts["Priority"].isin(["High", "Critical"]).sum()) if not alerts.empty else 0
        medium_count = int((alerts["Priority"] == "Medium").sum()) if not alerts.empty else 0
        healthy_count = int((alerts["Priority"] == "Low").sum()) if not alerts.empty else 0
        total_records = len(alerts)

        # Top KPI row
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Records Analysed", f"{total_records:,}")
        k2.metric("High / Critical Risks", f"{risk_count:,}", delta="Needs action" if risk_count else "No high risk", delta_color="inverse" if risk_count else "normal")
        k3.metric("Medium Priority", f"{medium_count:,}")
        k4.metric("Healthy / Normal", f"{healthy_count:,}")
        k5.metric("Risk Areas", f"{int(alerts.loc[alerts['Priority'].isin(['High','Critical']), 'Area'].nunique()) if not alerts.empty else 0}/7")

        # Status banner
        if risk_count:
            st.markdown(f"""<div style="background:#FDE8E7;border:1px solid #F3B5B2;border-left:7px solid {RED};padding:14px 18px;border-radius:12px;margin:10px 0 18px 0;color:#8F1717"><b>⚠ ACTION REQUIRED:</b> {risk_count} high/critical risk record(s) detected across the integrated PLM–ERP data. Review the red items and priority list below.</div>""", unsafe_allow_html=True)
        else:
            st.markdown(f"""<div style="background:#E4F5E9;border:1px solid #B8E2C4;border-left:7px solid {GREEN};padding:14px 18px;border-radius:12px;margin:10px 0 18px 0;color:#176B35"><b>✓ ALL CLEAR:</b> No high/critical risks were detected in the uploaded records. Continue monitoring medium-priority items.</div>""", unsafe_allow_html=True)

        # Area-specific operational KPIs
        st.subheader("Operational Health at a Glance")
        operational = [
            ("BOM mismatches", int((bom["BOM_Status"] == "Mismatch").sum()) if not bom.empty else None),
            ("Inventory stockout", int((inventory["Inventory_Risk"] == "Stockout Risk").sum()) if not inventory.empty else None),
            ("MRP shortages", int(mrp["MRP_Status"].isin(["Shortage", "Critical Shortage"]).sum()) if not mrp.empty else None),
            ("PO delivery delays", int(purchase["Delivery_Risk"].isin(["Delayed", "Critical Delay", "Overdue"]).sum()) if not purchase.empty else None),
            ("Supplier high risk", int((supplier["Supplier_Risk"] == "High Risk").sum()) if not supplier.empty else None),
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
