"""Chatbot URLs"""
from django.shortcuts import redirect
from django.urls import path
from . import views
from . import powerbi_api
from . import db_analyzer

urlpatterns = [
    path('', views.index, name='index'),
    path('chat/', lambda r: redirect('chat_category', category='production'), name='chat'),
    path('chat/<slug:category>/', views.chat, name='chat_category'),
    path('powerbi/', views.powerbi, name='powerbi'),
    path('db-analysis/', views.db_analysis_page, name='db_analysis_page'),
    path('api/chat/', views.chat_api, name='chat_api'),
    path('api/chat/sessions/', views.get_chat_sessions, name='get_chat_sessions'),
    path('api/chat/sessions/create/', views.create_chat_session, name='create_chat_session'),
    path('api/chat/sessions/<int:session_id>/', views.get_session_messages, name='get_session_messages'),
    path('api/chat/sessions/<int:session_id>/delete/', views.delete_chat_session, name='delete_chat_session'),
    path('api/welcome/', views.get_welcome_message, name='get_welcome_message'),
    path('api/db/analyze/', db_analyzer.analyze_database, name='analyze_database'),
    path('api/powerbi/daily-kpis/', powerbi_api.get_daily_kpis, name='powerbi_daily_kpis'),
    path('api/powerbi/daily-works/', powerbi_api.get_daily_works, name='powerbi_daily_works'),
    path('api/powerbi/work-stats/', powerbi_api.get_work_stats, name='powerbi_work_stats'),
    path('api/powerbi/quality-stats/', powerbi_api.get_quality_stats, name='powerbi_quality_stats'),
    path('api/powerbi/outsource-stats/', powerbi_api.get_outsource_stats, name='powerbi_outsource_stats'),
    path('api/powerbi/customer-stats/', powerbi_api.get_customer_stats, name='powerbi_customer_stats'),
    path('api/powerbi/product-stats/', powerbi_api.get_product_stats, name='powerbi_product_stats'),
    path('api/powerbi/department-stats/', powerbi_api.get_department_stats, name='powerbi_department_stats'),
    path('api/powerbi/delivery-stats/', powerbi_api.get_delivery_stats, name='powerbi_delivery_stats'),
    path('api/powerbi/ocap-stats/', powerbi_api.get_ocap_stats, name='powerbi_ocap_stats'),
    path('api/powerbi/specout-stats/', powerbi_api.get_specout_stats, name='powerbi_specout_stats'),
    path('api/powerbi/except-nc-stats/', powerbi_api.get_except_nc_stats, name='powerbi_except_nc_stats'),
    path('api/powerbi/except-ir-stats/', powerbi_api.get_except_ir_stats, name='powerbi_except_ir_stats'),
    path('api/powerbi/voc-stats/', powerbi_api.get_voc_stats, name='powerbi_voc_stats'),
    path('api/powerbi/npo-stats/', powerbi_api.get_npo_stats, name='powerbi_npo_stats'),
    path('api/powerbi/sop-stats/', powerbi_api.get_sop_stats, name='powerbi_sop_stats'),
    path('api/powerbi/po-stats/', powerbi_api.get_po_stats, name='powerbi_po_stats'),
    path('api/powerbi/sales-stats/', powerbi_api.get_sales_stats, name='powerbi_sales_stats'),
    path('api/powerbi/stock-stats/', powerbi_api.get_stock_stats, name='powerbi_stock_stats'),
    path('api/powerbi/inout-stats/', powerbi_api.get_inout_stats, name='powerbi_inout_stats'),
    path('api/powerbi/master-summary/', powerbi_api.get_master_summary, name='powerbi_master_summary'),
]
