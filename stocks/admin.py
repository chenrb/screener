from django.contrib import admin
from stocks.models import (
    StockList, DailyQuote, StockSyncStatus, SectorList,
    StockSector, RpsDaily, RsiDaily, MaDaily,
    ShareStructure, IncomeStatement, BalanceSheet,
    CashflowStatement, Dividend, StockNews, MacroNews,
)


@admin.register(StockList)
class StockListAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'updated_at']
    search_fields = ['code', 'name']


@admin.register(DailyQuote)
class DailyQuoteAdmin(admin.ModelAdmin):
    list_display = ['code', 'trade_date', 'close', 'volume', 'pct_chg']
    list_filter = ['trade_date']
    search_fields = ['code']
    date_hierarchy = 'trade_date'
    show_full_result_count = False


@admin.register(StockSyncStatus)
class StockSyncStatusAdmin(admin.ModelAdmin):
    list_display = ['code', 'last_sync_date']
    search_fields = ['code']


@admin.register(SectorList)
class SectorListAdmin(admin.ModelAdmin):
    list_display = ['sector_code', 'sector_name', 'sector_type']
    list_filter = ['sector_type']
    search_fields = ['sector_code', 'sector_name']


@admin.register(StockSector)
class StockSectorAdmin(admin.ModelAdmin):
    list_display = ['code', 'sector_code']
    search_fields = ['code', 'sector_code']
    show_full_result_count = False


@admin.register(RpsDaily)
class RpsDailyAdmin(admin.ModelAdmin):
    list_display = ['code', 'trade_date', 'rps10', 'rps20', 'rps50', 'rps120', 'rps250']
    list_filter = ['trade_date']
    search_fields = ['code']
    date_hierarchy = 'trade_date'
    show_full_result_count = False


@admin.register(RsiDaily)
class RsiDailyAdmin(admin.ModelAdmin):
    list_display = ['code', 'trade_date', 'rsi6', 'rsi14']
    list_filter = ['trade_date']
    search_fields = ['code']
    date_hierarchy = 'trade_date'
    show_full_result_count = False


@admin.register(MaDaily)
class MaDailyAdmin(admin.ModelAdmin):
    list_display = ['code', 'trade_date', 'ma5', 'ma10', 'ma20', 'ma50']
    list_filter = ['trade_date']
    search_fields = ['code']
    date_hierarchy = 'trade_date'
    show_full_result_count = False


@admin.register(ShareStructure)
class ShareStructureAdmin(admin.ModelAdmin):
    list_display = ['code', 'trade_date', 'total_share', 'float_share']
    list_filter = ['trade_date']
    search_fields = ['code']
    date_hierarchy = 'trade_date'
    show_full_result_count = False


@admin.register(IncomeStatement)
class IncomeStatementAdmin(admin.ModelAdmin):
    list_display = ['code', 'report_date', 'report_type', 'total_revenue', 'net_income_parent', 'eps']
    list_filter = ['report_date']
    search_fields = ['code']
    date_hierarchy = 'report_date'
    show_full_result_count = False


@admin.register(BalanceSheet)
class BalanceSheetAdmin(admin.ModelAdmin):
    list_display = ['code', 'report_date', 'total_assets', 'total_liabilities', 'total_equity']
    list_filter = ['report_date']
    search_fields = ['code']
    date_hierarchy = 'report_date'
    show_full_result_count = False


@admin.register(CashflowStatement)
class CashflowStatementAdmin(admin.ModelAdmin):
    list_display = ['code', 'report_date', 'ocf', 'icf', 'fcf', 'capex']
    list_filter = ['report_date']
    search_fields = ['code']
    date_hierarchy = 'report_date'
    show_full_result_count = False


@admin.register(Dividend)
class DividendAdmin(admin.ModelAdmin):
    list_display = ['code', 'ex_date', 'div_type', 'div_amount']
    list_filter = ['ex_date', 'div_type']
    search_fields = ['code']
    date_hierarchy = 'ex_date'
    show_full_result_count = False


@admin.register(StockNews)
class StockNewsAdmin(admin.ModelAdmin):
    list_display = ['title', 'pub_date', 'source', 'related_codes']
    list_filter = ['pub_date']
    search_fields = ['title', 'related_codes']
    date_hierarchy = 'pub_date'
    show_full_result_count = False


@admin.register(MacroNews)
class MacroNewsAdmin(admin.ModelAdmin):
    list_display = ['title', 'pub_date', 'source', 'category']
    list_filter = ['category', 'pub_date']
    search_fields = ['title']
    date_hierarchy = 'pub_date'
    show_full_result_count = False
