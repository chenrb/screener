from django.urls import path
from stocks.api import views

urlpatterns = [
    # Stocks
    path('stocks/', views.stock_list),
    path('stocks/search/', views.stock_search),
    path('stocks/<str:code>/', views.stock_detail),
    path('stocks/<str:code>/history/', views.stock_history),

    # RPS
    path('rps/strong-stocks/', views.rps_strong_stocks),
    path('rps/stock/<str:code>/history/', views.rps_stock_history),

    # RSI
    path('rsi/signals/', views.rsi_signals),
    path('rsi/stock/<str:code>/history/', views.rsi_stock_history),

    # Sectors
    path('sectors/', views.sector_list),
    path('sectors/<str:sector_code>/stocks/', views.sector_stocks),

    # Pullback
    path('pullback/scan/', views.pullback_scan),

    # Sync
    path('sync/stock-list/', views.sync_stock_list_trigger),
    path('sync/daily-quotes/', views.sync_daily_quotes_trigger),
    path('sync/sectors/', views.sync_sectors_trigger),
    path('sync/pipeline/', views.sync_pipeline_trigger),

    # Stats
    path('stats/overview/', views.stats_overview),

    # Financial Data
    path('financial/income-statement/<str:code>/', views.financial_income_statement),
    path('financial/balance-sheet/<str:code>/', views.financial_balance_sheet),
    path('financial/cashflow-statement/<str:code>/', views.financial_cashflow_statement),
    path('financial/share-structure/<str:code>/', views.financial_share_structure),
    path('financial/dividend/<str:code>/', views.financial_dividend),
    path('financial/stock-news/<str:code>/', views.financial_stock_news),
    path('financial/macro-news/', views.financial_macro_news),
    path('financial/sync/<str:data_type>/', views.financial_sync),
]
