from rest_framework import serializers
from stocks.models import (
    StockList, DailyQuote, StockSyncStatus, SectorList,
    StockSector, RpsDaily, RsiDaily, MaDaily,
    ShareStructure, IncomeStatement, BalanceSheet,
    CashflowStatement, Dividend, StockNews, MacroNews,
)


class StockSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockList
        fields = ['code', 'name']


class DailyQuoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyQuote
        fields = ['code', 'trade_date', 'open', 'high', 'low', 'close',
                  'volume', 'amount', 'pct_chg', 'turn',
                  'pe_ttm', 'pb_mrq', 'ps_ttm', 'pcf_ncf_ttm']


class StockHistoryPointSerializer(serializers.Serializer):
    date = serializers.CharField()
    open = serializers.FloatField(required=False, allow_null=True)
    high = serializers.FloatField(required=False, allow_null=True)
    low = serializers.FloatField(required=False, allow_null=True)
    close = serializers.FloatField()
    volume = serializers.FloatField(required=False, allow_null=True)
    amount = serializers.FloatField(required=False, allow_null=True)
    pct_chg = serializers.FloatField(required=False, allow_null=True)
    turn = serializers.FloatField(required=False, allow_null=True)
    pe_ttm = serializers.FloatField(required=False, allow_null=True)
    pb_mrq = serializers.FloatField(required=False, allow_null=True)


class StockHistorySerializer(serializers.Serializer):
    code = serializers.CharField()
    history = StockHistoryPointSerializer(many=True)


class SectorListSerializer(serializers.ModelSerializer):
    class Meta:
        model = SectorList
        fields = ['sector_code', 'sector_name', 'sector_type']


class RpsDailySerializer(serializers.ModelSerializer):
    class Meta:
        model = RpsDaily
        fields = ['code', 'trade_date', 'rps10', 'rps20', 'rps50', 'rps120', 'rps250']


class RsiDailySerializer(serializers.ModelSerializer):
    class Meta:
        model = RsiDaily
        fields = ['code', 'trade_date', 'rsi6', 'rsi14']


class MaDailySerializer(serializers.ModelSerializer):
    class Meta:
        model = MaDaily
        fields = ['code', 'trade_date', 'ma5', 'ma10', 'ma20', 'ma30', 'ma50', 'ma120', 'ma250']


class StrongStockSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    sector_name = serializers.CharField()
    rps10 = serializers.FloatField(required=False, allow_null=True)
    rps20 = serializers.FloatField(required=False, allow_null=True)
    rps50 = serializers.FloatField(required=False, allow_null=True)
    rps120 = serializers.FloatField(required=False, allow_null=True)
    rps250 = serializers.FloatField(required=False, allow_null=True)
    close = serializers.FloatField(required=False, allow_null=True)
    pct_chg = serializers.FloatField(required=False, allow_null=True)


class StrongStocksResponseSerializer(serializers.Serializer):
    date = serializers.CharField()
    count = serializers.IntegerField()
    stocks = StrongStockSerializer(many=True)


class RsiSignalSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    sector_name = serializers.CharField()
    rsi6 = serializers.FloatField(required=False, allow_null=True)
    rsi14 = serializers.FloatField(required=False, allow_null=True)
    signal = serializers.CharField()
    close = serializers.FloatField(required=False, allow_null=True)
    pct_chg = serializers.FloatField(required=False, allow_null=True)


class RsiSignalsResponseSerializer(serializers.Serializer):
    date = serializers.CharField()
    count = serializers.IntegerField()
    signals = RsiSignalSerializer(many=True)


class PullbackResultSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    sector_name = serializers.CharField()
    rps_value = serializers.FloatField(required=False, allow_null=True)
    rsi_value = serializers.FloatField(required=False, allow_null=True)
    ma_type = serializers.CharField()
    ma_value = serializers.FloatField(required=False, allow_null=True)
    close = serializers.FloatField(required=False, allow_null=True)
    pct_chg = serializers.FloatField(required=False, allow_null=True)
    pct_chg_5d = serializers.FloatField(required=False, allow_null=True)
    pct_chg_10d = serializers.FloatField(required=False, allow_null=True)
    volume_ratio = serializers.FloatField(required=False, allow_null=True)
    is_pullback = serializers.BooleanField()


class PullbackResponseSerializer(serializers.Serializer):
    date = serializers.CharField()
    count = serializers.IntegerField()
    stocks = PullbackResultSerializer(many=True)


class SyncTriggerSerializer(serializers.Serializer):
    status = serializers.CharField()
    command = serializers.CharField()


class StatsOverviewSerializer(serializers.Serializer):
    stock_count = serializers.IntegerField()
    quote_count = serializers.IntegerField()
    latest_trade_date = serializers.CharField(allow_null=True)
    rps_latest_date = serializers.CharField(allow_null=True)
    rsi_latest_date = serializers.CharField(allow_null=True)
    ma_latest_date = serializers.CharField(allow_null=True)


# ─── Financial Data Serializers ──────────────────────────────────────

class ShareStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShareStructure
        fields = ['code', 'trade_date', 'total_share', 'float_share']


class IncomeStatementSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncomeStatement
        fields = [
            'code', 'report_date', 'report_type',
            'total_revenue', 'revenue', 'total_cogs', 'cogs', 'gross_profit',
            'operating_profit', 'total_profit', 'net_income', 'net_income_parent',
            'eps', 'diluted_eps',
        ]


class BalanceSheetSerializer(serializers.ModelSerializer):
    class Meta:
        model = BalanceSheet
        fields = [
            'code', 'report_date', 'report_type',
            'total_assets', 'total_current_assets', 'total_non_current_assets',
            'total_liabilities', 'total_current_liabilities', 'total_non_current_liabilities',
            'total_equity', 'equity_parent', 'cash', 'accounts_receivable', 'inventory',
            'short_term_debt', 'long_term_debt',
        ]


class CashflowStatementSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashflowStatement
        fields = [
            'code', 'report_date', 'report_type',
            'ocf', 'icf', 'fcf', 'net_change_cash', 'capex',
        ]


class DividendSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dividend
        fields = ['code', 'ex_date', 'div_type', 'div_amount']


class StockNewsSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockNews
        fields = ['id', 'title', 'content', 'source', 'url', 'pub_date', 'related_codes']


class MacroNewsSerializer(serializers.ModelSerializer):
    class Meta:
        model = MacroNews
        fields = ['id', 'title', 'content', 'source', 'url', 'pub_date', 'category']


# ─── Response Wrappers ───────────────────────────────────────────────

class StockListResponseSerializer(serializers.Serializer):
    stocks = StockSerializer(many=True)
    total = serializers.IntegerField()


class StockSearchResponseSerializer(serializers.Serializer):
    stocks = StockSerializer(many=True)


class RpsHistoryPointSerializer(serializers.Serializer):
    date = serializers.CharField()
    rps10 = serializers.FloatField(required=False, allow_null=True)
    rps20 = serializers.FloatField(required=False, allow_null=True)
    rps50 = serializers.FloatField(required=False, allow_null=True)
    rps120 = serializers.FloatField(required=False, allow_null=True)
    rps250 = serializers.FloatField(required=False, allow_null=True)


class RpsStockHistoryResponseSerializer(serializers.Serializer):
    code = serializers.CharField()
    history = RpsHistoryPointSerializer(many=True)


class RsiHistoryPointSerializer(serializers.Serializer):
    date = serializers.CharField()
    rsi6 = serializers.FloatField(required=False, allow_null=True)
    rsi14 = serializers.FloatField(required=False, allow_null=True)


class RsiStockHistoryResponseSerializer(serializers.Serializer):
    code = serializers.CharField()
    history = RsiHistoryPointSerializer(many=True)


class SectorListResponseSerializer(serializers.Serializer):
    sectors = SectorListSerializer(many=True)


class SectorStocksResponseSerializer(serializers.Serializer):
    sector_code = serializers.CharField()
    stocks = StockSerializer(many=True)
    count = serializers.IntegerField()


class FinancialDataResponseSerializer(serializers.Serializer):
    code = serializers.CharField(required=False)
    count = serializers.IntegerField()
    data = serializers.ListField()


class FinancialSyncResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()
