from django.db import models


class StockList(models.Model):
    code = models.CharField(primary_key=True, max_length=10)
    name = models.CharField(max_length=20, blank=True, null=True)
    total_shares = models.BigIntegerField(blank=True, null=True)
    circulating_shares = models.BigIntegerField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "stock_list"


class DailyQuote(models.Model):
    code = models.CharField(max_length=10)
    trade_date = models.DateField()
    open = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    high = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    low = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    close = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    volume = models.BigIntegerField(blank=True, null=True)
    amount = models.DecimalField(max_digits=18, decimal_places=3, blank=True, null=True)
    pct_chg = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    turn = models.DecimalField(max_digits=8, decimal_places=4, blank=True, null=True)
    pe_ttm = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)
    pb_mrq = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)
    ps_ttm = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)
    pcf_ncf_ttm = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)

    class Meta:
        db_table = "daily_quotes"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "trade_date"],
                name="uq_daily_quotes_code_date",
            ),
        ]
        indexes = [
            models.Index(fields=["trade_date"], name="idx_daily_quotes_trade_date"),
            models.Index(fields=["code"], name="idx_daily_quotes_code"),
        ]


class StockSyncStatus(models.Model):
    code = models.CharField(primary_key=True, max_length=10)
    last_sync_date = models.DateField(blank=True, null=True)

    class Meta:
        db_table = "stock_sync_status"


class SectorList(models.Model):
    sector_code = models.CharField(primary_key=True, max_length=20)
    sector_name = models.CharField(max_length=30)
    sector_type = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        db_table = "sector_list"


class StockSector(models.Model):
    code = models.CharField(max_length=10)
    sector_code = models.CharField(max_length=20)

    class Meta:
        db_table = "stock_sector"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "sector_code"],
                name="uq_stock_sector_code_sector",
            ),
        ]
        indexes = [
            models.Index(fields=["code"], name="idx_stock_sector_code"),
            models.Index(fields=["sector_code"], name="idx_stock_sector_sector_code"),
        ]


class RpsDaily(models.Model):
    code = models.CharField(max_length=10)
    trade_date = models.DateField()
    rps10 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    rps20 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    rps50 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    rps120 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    rps250 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)

    class Meta:
        db_table = "rps_daily"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "trade_date"],
                name="uq_rps_daily_code_date",
            ),
        ]
        indexes = [
            models.Index(fields=["trade_date"], name="idx_rps_daily_date"),
        ]


class RsiDaily(models.Model):
    code = models.CharField(max_length=10)
    trade_date = models.DateField()
    rsi6 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    rsi14 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)

    class Meta:
        db_table = "rsi_daily"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "trade_date"],
                name="uq_rsi_daily_code_date",
            ),
        ]
        indexes = [
            models.Index(fields=["trade_date"], name="idx_rsi_daily_date"),
        ]


class MaDaily(models.Model):
    code = models.CharField(max_length=10)
    trade_date = models.DateField()
    ma5 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ma10 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ma20 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ma30 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ma50 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ma120 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ma250 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)

    class Meta:
        db_table = "ma_daily"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "trade_date"],
                name="uq_ma_daily_code_date",
            ),
        ]
        indexes = [
            models.Index(fields=["trade_date"], name="idx_ma_daily_date"),
        ]


class ShareStructure(models.Model):
    code = models.CharField(max_length=10)
    trade_date = models.DateField()
    total_share = models.BigIntegerField(blank=True, null=True)
    float_share = models.BigIntegerField(blank=True, null=True)

    class Meta:
        db_table = "share_structure"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "trade_date"],
                name="uq_share_structure_code_date",
            ),
        ]
        indexes = [
            models.Index(fields=["trade_date"], name="idx_share_structure_date"),
        ]


class IncomeStatement(models.Model):
    code = models.CharField(max_length=10)
    report_date = models.DateField()
    report_type = models.CharField(max_length=10, blank=True, null=True)
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    revenue = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_cogs = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    cogs = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    gross_profit = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    operating_profit = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_profit = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    net_income = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    net_income_parent = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    eps = models.DecimalField(max_digits=12, decimal_places=4, blank=True, null=True)
    diluted_eps = models.DecimalField(max_digits=12, decimal_places=4, blank=True, null=True)

    class Meta:
        db_table = "income_statement"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "report_date"],
                name="uq_income_code_report_date",
            ),
        ]
        indexes = [
            models.Index(fields=["report_date"], name="idx_income_report_date"),
        ]


class BalanceSheet(models.Model):
    code = models.CharField(max_length=10)
    report_date = models.DateField()
    report_type = models.CharField(max_length=10, blank=True, null=True)
    total_assets = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_current_assets = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_non_current_assets = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_liabilities = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_current_liabilities = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_non_current_liabilities = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    total_equity = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    equity_parent = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    cash = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    accounts_receivable = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    inventory = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    short_term_debt = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    long_term_debt = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)

    class Meta:
        db_table = "balance_sheet"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "report_date"],
                name="uq_balance_code_report_date",
            ),
        ]
        indexes = [
            models.Index(fields=["report_date"], name="idx_balance_report_date"),
        ]


class CashflowStatement(models.Model):
    code = models.CharField(max_length=10)
    report_date = models.DateField()
    report_type = models.CharField(max_length=10, blank=True, null=True)
    ocf = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    icf = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    fcf = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    net_change_cash = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    capex = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)

    class Meta:
        db_table = "cashflow_statement"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "report_date"],
                name="uq_cashflow_code_report_date",
            ),
        ]
        indexes = [
            models.Index(fields=["report_date"], name="idx_cashflow_report_date"),
        ]


class Dividend(models.Model):
    code = models.CharField(max_length=10)
    ex_date = models.DateField()
    div_type = models.CharField(max_length=20)
    div_amount = models.DecimalField(max_digits=12, decimal_places=4, blank=True, null=True)

    class Meta:
        db_table = "dividend"
        constraints = [
            models.UniqueConstraint(
                fields=["code", "ex_date", "div_type"],
                name="uq_dividend_code_date_type",
            ),
        ]
        indexes = [
            models.Index(fields=["ex_date"], name="idx_dividend_ex_date"),
        ]


class StockNews(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True, null=True)
    source = models.CharField(max_length=50, blank=True, null=True)
    url = models.URLField(max_length=500, blank=True, null=True)
    pub_date = models.DateTimeField(blank=True, null=True)
    related_codes = models.CharField(max_length=200, blank=True, null=True)

    class Meta:
        db_table = "stock_news"
        indexes = [
            models.Index(fields=["related_codes"], name="idx_stock_news_codes"),
            models.Index(fields=["pub_date"], name="idx_stock_news_pub_date"),
        ]


class MacroNews(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True, null=True)
    source = models.CharField(max_length=50, blank=True, null=True)
    url = models.URLField(max_length=500, blank=True, null=True)
    pub_date = models.DateTimeField(blank=True, null=True)
    category = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        db_table = "macro_news"
        indexes = [
            models.Index(fields=["pub_date"], name="idx_macro_news_pub_date"),
            models.Index(fields=["category"], name="idx_macro_news_category"),
        ]
