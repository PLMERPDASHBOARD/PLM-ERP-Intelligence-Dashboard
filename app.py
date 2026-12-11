            try:
                pb, eb = plm_file.getvalue(), erp_file.getvalue()
                ps, es = read_workbook(pb), read_workbook(eb)
                st.session_state.plm_sheets, st.session_state.erp_sheets = ps, es
                st.session_state.plm_bytes, st.session_state.erp_bytes = pb, eb
                st.session_state.plm_filename, st.session_state.erp_filename = plm_file.name, erp_file.name
                data_map = prepare_data(ps, es)
                results = build_results(data_map, es)
                fingerprint = hashlib.sha256(pb + eb).hexdigest()
                metrics_data = {
                    "BOM Mismatches": int((results["BOM"].get("BOM_Status", pd.Series(dtype=str)) == "Mismatch").sum()),
                    "Inventory Stockout Risk": int((results["Inventory"].get("Inventory_Risk", pd.Series(dtype=str)) == "Stockout Risk").sum()),
                    "MRP Shortages": int(results["MRP"].get("MRP_Status", pd.Series(dtype=str)).isin(["Shortage", "Critical Shortage"]).sum()),
                    "PO Delivery Risks": int(results["Purchase"].get("Delivery_Risk", pd.Series(dtype=str)).isin(["Delayed", "Critical Delay", "Overdue"]).sum()),
                    "Production Risks": int(results["Production"].get("Production_Risk", pd.Series(dtype=str)).isin(["Delayed", "Material Shortage"]).sum())
                }
                tables_data = {k: v.to_dict("records") for k, v in results.items()}
                report_id = save_report(plm_file.name, erp_file.name, fingerprint, metrics_data, tables_data, pb, eb)
                st.success(f"Workbooks processed successfully. Report: {report_id}")
                st.subheader("Detected Workbook Sheets")
                st.write("PLM sheets:", list(ps.keys()))
                st.write("ERP sheets:", list(es.keys()))
                st.subheader("Data Recognition Check")
                for key, df in data_map.items():
                    if df.empty:
                        st.error(f"{key}: required sheet was not detected.")
                    else:
                        st.success(f"{key}: {len(df):,} source records detected.")
                        st.caption("Columns: " + ", ".join(map(str, df.columns)))
                st.subheader("Analysis Output Check")
                for key, df in results.items():
                    st.write(f"{key}: {len(df):,} analysed rows" if not df.empty else f"{key}: analysis could not be generated; check required columns")
            except Exception as exc:
                st.error(f"Processing error: {exc}")

# ============================================================
# LOAD CURRENT DATA
# ============================================================
data = None
results = {k: pd.DataFrame() for k in ["BOM", "Inventory", "MRP", "Purchase", "ECO", "Supplier", "Production"]}
if st.session_state.plm_sheets is not None and st.session_state.erp_sheets is not None:
    data = prepare_data(st.session_state.plm_sheets, st.session_state.erp_sheets)
    results = build_results(data, st.session_state.erp_sheets)
bom, inventory, mrp = results["BOM"], results["Inventory"], results["MRP"]
purchase, eco, supplier, production = results["Purchase"], results["ECO"], results["Supplier"], results["Production"]

# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================
if page == "Executive Dashboard":
    st.header("Executive Dashboard")
    if data is None:
        st.warning("Upload and process the PLM and ERP workbooks first.")
        st.info("Go to **Upload PLM & ERP Data** in the navigation menu. The dashboard uses two workbook uploads only.")
    else:
        st.caption(f"PLM: {st.session_state.plm_filename} | ERP: {st.session_state.erp_filename}")
        metric([
            ("BOM Mismatches", int((bom["BOM_Status"] == "Mismatch").sum()) if not bom.empty else "No data"),
            ("Inventory Stockout Risk", int((inventory["Inventory_Risk"] == "Stockout Risk").sum()) if not inventory.empty else "No data"),
            ("MRP Shortages", int(mrp["MRP_Status"].isin(["Shortage", "Critical Shortage"]).sum()) if not mrp.empty else "No data"),
            ("PO Delivery Risks", int(purchase["Delivery_Risk"].isin(["Delayed", "Critical Delay", "Overdue"]).sum()) if not purchase.empty else "No data")
        ])
        metric([
            ("ECO Records", len(eco) if not eco.empty else "No data"),
            ("Supplier Records", len(supplier) if not supplier.empty else "No data"),
            ("Production Records", len(production) if not production.empty else "No data")
        ])
        st.divider(); st.subheader("Seven Intelligence Visualisations")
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
        st.divider(); st.subheader("Detailed Priority Tables")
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
