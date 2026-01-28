#!/usr/bin/env python3
"""
Add supply chain analytics functions and dashboard to dicia3.py
"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

original = content

# 1. Add supply chain analytics functions after get_admin_kpis
supply_chain_functions = '''

def get_supply_chain_kpis():
    """Calculate supply chain KPIs"""
    conn = get_connection()
    if not conn:
        return None
    
    cursor = conn.cursor(dictionary=True)
    
    # Total Suppliers
    cursor.execute("SELECT COUNT(*) as count FROM sellers")
    total_suppliers = cursor.fetchone()['count']
    
    # Total Delivery Partners
    cursor.execute("SELECT COUNT(*) as count FROM delivery_partners")
    total_delivery_partners = cursor.fetchone()['count']
    
    # Orders by Status (Supply Chain Stages)
    cursor.execute("""
        SELECT status, COUNT(*) as count 
        FROM orders 
        GROUP BY status
        ORDER BY 
            CASE status
                WHEN 'Placed' THEN 1
                WHEN 'Packed' THEN 2
                WHEN 'Shipped' THEN 3
                WHEN 'Out for Delivery' THEN 4
                WHEN 'Delivered' THEN 5
                ELSE 6
            END
    """)
    orders_by_status = cursor.fetchall()
    
    # Supplier Performance
    cursor.execute("""
        SELECT 
            s.seller_email,
            s.brand_name as supplier_name,
            s.warehouse_addr as warehouse_location,
            COUNT(o.order_id) as total_orders,
            SUM(o.total_price) as total_revenue,
            COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) as delivered_orders,
            COUNT(CASE WHEN o.status = 'Placed' THEN 1 END) as pending_orders,
            COUNT(CASE WHEN o.status = 'Packed' THEN 1 END) as packed_orders,
            COUNT(CASE WHEN o.status = 'Shipped' THEN 1 END) as shipped_orders,
            CASE 
                WHEN COUNT(o.order_id) > 0 
                THEN (COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) / COUNT(o.order_id)) * 100
                ELSE 0
            END as fulfillment_rate
        FROM sellers s
        LEFT JOIN orders o ON s.email = o.seller_email
        GROUP BY s.seller_email, s.brand_name, s.warehouse_addr
        ORDER BY total_orders DESC
    """)
    supplier_performance = cursor.fetchall()
    
    # Delivery Partner Performance
    cursor.execute("""
        SELECT 
            dp.email,
            dp.name as delivery_partner_name,
            dp.vehicle_no,
            dp.status as availability_status,
            COUNT(o.order_id) as total_deliveries,
            COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) as successful_deliveries,
            COUNT(CASE WHEN o.status IN ('Shipped', 'Out for Delivery') THEN 1 END) as active_deliveries,
            CASE 
                WHEN COUNT(o.order_id) > 0 
                THEN (COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) / COUNT(o.order_id)) * 100
                ELSE 0
            END as success_rate
        FROM delivery_partners dp
        LEFT JOIN orders o ON dp.email = o.delivery_email
        GROUP BY dp.email, dp.name, dp.vehicle_no, dp.status
        ORDER BY total_deliveries DESC
    """)
    delivery_performance = cursor.fetchall()
    
    # Order Fulfillment Time Analysis
    cursor.execute("""
        SELECT 
            DATE(created_at) as order_date,
            COUNT(*) as orders_placed,
            AVG(CASE 
                WHEN status = 'Delivered' 
                THEN TIMESTAMPDIFF(HOUR, created_at, NOW())
                ELSE NULL
            END) as avg_fulfillment_hours
        FROM orders
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY DATE(created_at)
        ORDER BY order_date DESC
    """)
    fulfillment_trends = cursor.fetchall()
    
    # Supply Chain Flow (Orders at each stage)
    cursor.execute("""
        SELECT 
            o.order_id,
            o.product_name,
            s.brand_name as supplier,
            s.warehouse_addr as warehouse,
            dp.name as delivery_partner,
            o.status,
            o.created_at,
            CASE 
                WHEN o.status = 'Placed' THEN 'Order Placed - Awaiting Packing'
                WHEN o.status = 'Packed' THEN 'At Warehouse - Ready to Ship'
                WHEN o.status = 'Shipped' THEN 'In Transit - Assigned to Delivery'
                WHEN o.status = 'Out for Delivery' THEN 'Out for Delivery - On the Way'
                WHEN o.status = 'Delivered' THEN 'Delivered - Completed'
                ELSE o.status
            END as supply_chain_stage
        FROM orders o
        LEFT JOIN sellers s ON o.seller_email = s.email
        LEFT JOIN delivery_partners dp ON o.delivery_email = dp.email
        ORDER BY o.created_at DESC
        LIMIT 50
    """)
    supply_chain_flow = cursor.fetchall()
    
    # Geographic Distribution
    cursor.execute("""
        SELECT 
            s.warehouse_addr as location,
            COUNT(DISTINCT s.email) as suppliers,
            COUNT(o.order_id) as orders,
            SUM(o.total_price) as revenue
        FROM sellers s
        LEFT JOIN orders o ON s.email = o.seller_email
        GROUP BY s.warehouse_addr
        ORDER BY orders DESC
    """)
    geographic_distribution = cursor.fetchall()
    
    # Bottleneck Analysis (Average time at each stage)
    cursor.execute("""
        SELECT 
            status,
            COUNT(*) as order_count,
            AVG(TIMESTAMPDIFF(HOUR, created_at, NOW())) as avg_hours_at_stage
        FROM orders
        WHERE status NOT IN ('Delivered', 'Cancelled')
        GROUP BY status
        ORDER BY avg_hours_at_stage DESC
    """)
    bottleneck_analysis = cursor.fetchall()
    
    conn.close()
    
    return {
        'total_suppliers': total_suppliers,
        'total_delivery_partners': total_delivery_partners,
        'orders_by_status': orders_by_status,
        'supplier_performance': supplier_performance,
        'delivery_performance': delivery_performance,
        'fulfillment_trends': fulfillment_trends,
        'supply_chain_flow': supply_chain_flow,
        'geographic_distribution': geographic_distribution,
        'bottleneck_analysis': bottleneck_analysis
    }

'''

# Add functions after get_admin_kpis
if 'def get_supply_chain_kpis' not in content:
    content = content.replace(
        "        'avg_order_value': avg_order_value\n    }\n\ndef insert_sample_scenario_data():",
        "        'avg_order_value': avg_order_value\n    }\n" + supply_chain_functions + "\ndef insert_sample_scenario_data():"
    )
    print("✅ Added supply chain analytics functions")

# 2. Update Admin menu to include Supply Chain
if 'Supply Chain' not in content.split('menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "System", "Audit Logs"])')[0] if 'menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "System", "Audit Logs"])' in content else '':
    content = content.replace(
        'menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "System", "Audit Logs"])',
        'menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "Supply Chain", "System", "Audit Logs"])'
    )
    print("✅ Updated Admin menu to include Supply Chain")

# 3. Add Supply Chain Dashboard section
supply_chain_dashboard = '''
            elif menu == "Supply Chain":
                if has_permission(user, role_type, 'analytics.view.platform'):
                    st.title("🔗 Supply Chain Analytics Dashboard")
                    st.markdown("### End-to-End Supply Chain Overview: Supplier → Warehouse → Delivery → Customer")
                    
                    sc_kpis = get_supply_chain_kpis()
                    if sc_kpis:
                        # Overview KPIs
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("Total Suppliers", sc_kpis['total_suppliers'])
                        with col2:
                            st.metric("Delivery Partners", sc_kpis['total_delivery_partners'])
                        with col3:
                            total_orders = sum([s['count'] for s in sc_kpis['orders_by_status']])
                            st.metric("Total Orders in System", total_orders)
                        with col4:
                            delivered = next((s['count'] for s in sc_kpis['orders_by_status'] if s['status'] == 'Delivered'), 0)
                            st.metric("Delivered Orders", delivered)
                        
                        st.divider()
                        
                        # Supply Chain Flow Visualization
                        st.subheader("📊 Supply Chain Status Distribution")
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            if sc_kpis['orders_by_status']:
                                status_df = pd.DataFrame(sc_kpis['orders_by_status'])
                                fig = px.pie(status_df, values='count', names='status',
                                            title="Orders by Supply Chain Stage",
                                            color_discrete_sequence=px.colors.sequential.RdYlGn_r)
                                st.plotly_chart(fig, use_container_width=True)
                        
                        with col2:
                            if sc_kpis['orders_by_status']:
                                status_df = pd.DataFrame(sc_kpis['orders_by_status'])
                                # Map status to supply chain stage
                                stage_mapping = {
                                    'Placed': 'Order Placed',
                                    'Packed': 'At Warehouse',
                                    'Shipped': 'In Transit',
                                    'Out for Delivery': 'Out for Delivery',
                                    'Delivered': 'Delivered'
                                }
                                status_df['stage'] = status_df['status'].map(stage_mapping).fillna(status_df['status'])
                                fig = px.bar(status_df, x='stage', y='count',
                                           title="Orders at Each Supply Chain Stage",
                                           labels={'count': 'Number of Orders', 'stage': 'Supply Chain Stage'},
                                           color='count',
                                           color_continuous_scale='Blues')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Supplier Performance
                        st.subheader("🏭 Supplier Performance Analysis")
                        if sc_kpis['supplier_performance']:
                            supplier_df = pd.DataFrame(sc_kpis['supplier_performance'])
                            
                            # Supplier metrics
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                avg_fulfillment = supplier_df['fulfillment_rate'].mean() if len(supplier_df) > 0 else 0
                                st.metric("Avg Fulfillment Rate", f"{avg_fulfillment:.1f}%")
                            with col2:
                                top_supplier = supplier_df.loc[supplier_df['total_orders'].idxmax()] if len(supplier_df) > 0 else None
                                if top_supplier is not None:
                                    st.metric("Top Supplier", top_supplier['supplier_name'])
                            with col3:
                                total_supplier_revenue = supplier_df['total_revenue'].sum() if len(supplier_df) > 0 else 0
                                st.metric("Total Supplier Revenue", f"₹{total_supplier_revenue:.2f}")
                            
                            # Supplier performance table
                            st.dataframe(
                                supplier_df[['supplier_name', 'warehouse_location', 'total_orders', 
                                           'delivered_orders', 'fulfillment_rate', 'total_revenue']],
                                use_container_width=True
                            )
                            
                            # Supplier performance chart
                            if len(supplier_df) > 0:
                                fig = px.bar(supplier_df.head(10), x='supplier_name', y='fulfillment_rate',
                                           title="Supplier Fulfillment Rate (%)",
                                           labels={'fulfillment_rate': 'Fulfillment Rate %', 'supplier_name': 'Supplier'},
                                           color='fulfillment_rate',
                                           color_continuous_scale='Greens')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Delivery Partner Performance
                        st.subheader("🚚 Delivery Partner Performance")
                        if sc_kpis['delivery_performance']:
                            delivery_df = pd.DataFrame(sc_kpis['delivery_performance'])
                            
                            # Delivery metrics
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                avg_success_rate = delivery_df['success_rate'].mean() if len(delivery_df) > 0 else 0
                                st.metric("Avg Delivery Success Rate", f"{avg_success_rate:.1f}%")
                            with col2:
                                total_active = delivery_df['active_deliveries'].sum() if len(delivery_df) > 0 else 0
                                st.metric("Active Deliveries", total_active)
                            with col3:
                                total_deliveries = delivery_df['total_deliveries'].sum() if len(delivery_df) > 0 else 0
                                st.metric("Total Deliveries", total_deliveries)
                            
                            # Delivery performance table
                            st.dataframe(
                                delivery_df[['delivery_partner_name', 'vehicle_no', 'availability_status',
                                           'total_deliveries', 'successful_deliveries', 'success_rate']],
                                use_container_width=True
                            )
                            
                            # Delivery performance chart
                            if len(delivery_df) > 0 and delivery_df['total_deliveries'].sum() > 0:
                                fig = px.bar(delivery_df[delivery_df['total_deliveries'] > 0], 
                                           x='delivery_partner_name', y='success_rate',
                                           title="Delivery Partner Success Rate (%)",
                                           labels={'success_rate': 'Success Rate %', 'delivery_partner_name': 'Delivery Partner'},
                                           color='success_rate',
                                           color_continuous_scale='Blues')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Supply Chain Flow (Recent Orders)
                        st.subheader("🔄 Real-Time Supply Chain Flow")
                        if sc_kpis['supply_chain_flow']:
                            flow_df = pd.DataFrame(sc_kpis['supply_chain_flow'])
                            st.dataframe(
                                flow_df[['order_id', 'product_name', 'supplier', 'warehouse', 
                                       'delivery_partner', 'supply_chain_stage', 'status']],
                                use_container_width=True
                            )
                        
                        st.divider()
                        
                        # Geographic Distribution
                        st.subheader("📍 Geographic Distribution")
                        if sc_kpis['geographic_distribution']:
                            geo_df = pd.DataFrame(sc_kpis['geographic_distribution'])
                            st.dataframe(geo_df, use_container_width=True)
                            
                            if len(geo_df) > 0:
                                fig = px.bar(geo_df, x='location', y='orders',
                                           title="Orders by Warehouse Location",
                                           labels={'orders': 'Number of Orders', 'location': 'Warehouse Location'},
                                           color='revenue',
                                           color_continuous_scale='Viridis')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Bottleneck Analysis
                        st.subheader("⚠️ Bottleneck Analysis")
                        if sc_kpis['bottleneck_analysis']:
                            bottleneck_df = pd.DataFrame(sc_kpis['bottleneck_analysis'])
                            if len(bottleneck_df) > 0:
                                st.info("💡 Stages with longest average time may indicate bottlenecks")
                                st.dataframe(bottleneck_df, use_container_width=True)
                                
                                fig = px.bar(bottleneck_df, x='status', y='avg_hours_at_stage',
                                           title="Average Time at Each Stage (Hours)",
                                           labels={'avg_hours_at_stage': 'Average Hours', 'status': 'Order Status'},
                                           color='avg_hours_at_stage',
                                           color_continuous_scale='Reds')
                                st.plotly_chart(fig, use_container_width=True)
                            else:
                                st.info("No bottleneck data available")
                        
                        st.divider()
                        
                        # Supply Chain Summary
                        st.subheader("📋 Supply Chain Summary")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("""
                            **Supply Chain Structure:**
                            - **Suppliers**: Source products and manage inventory
                            - **Warehouses**: Store and pack products (seller warehouse locations)
                            - **Delivery Partners**: Handle last-mile delivery
                            - **Customers**: End consumers
                            """)
                        with col2:
                            st.markdown("""
                            **Key Metrics:**
                            - Supplier fulfillment rate
                            - Delivery success rate
                            - Order flow through stages
                            - Geographic distribution
                            - Bottleneck identification
                            """)
                    else:
                        st.error("Unable to fetch supply chain data")
                else:
                    st.error("You don't have permission to view supply chain analytics")

'''

# Add Supply Chain dashboard before System menu
if 'elif menu == "Supply Chain":' not in content:
    # Find where to insert (before System menu)
    if 'elif menu == "System":' in content:
        content = content.replace(
            '            elif menu == "System":',
            supply_chain_dashboard + '\n            elif menu == "System":'
        )
        print("✅ Added Supply Chain Dashboard section")
    else:
        # Insert before the final if __name__ check
        content = content.replace(
            '                else:\n                    st.error("You don\'t have permission to view platform analytics")\n\nif __name__ == "__main__":',
            '                else:\n                    st.error("You don\'t have permission to view platform analytics")\n\n' + supply_chain_dashboard + '\nif __name__ == "__main__":'
        )
        print("✅ Added Supply Chain Dashboard section")

if content != original:
    with open('dicia3.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("\n✅ All supply chain analytics changes applied successfully!")
    print("📊 Supply Chain Dashboard is now available in Admin menu")
else:
    print("⚠️ No changes were made. The file may already have these changes.")
