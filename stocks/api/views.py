import threading
import logging
from datetime import date as date_type, timedelta

from django.db import connection, models
from django.db.models import Q, Avg, Max, Count
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample
from drf_spectacular.types import OpenApiTypes

from stocks.models import (
    StockList, DailyQuote, StockSyncStatus, SectorList,
    StockSector, RpsDaily, RsiDaily, MaDaily,
)
from stocks.api.serializers import (
    StockSerializer, StockHistorySerializer, StockHistoryPointSerializer,
    SectorListSerializer, StrongStocksResponseSerializer, StrongStockSerializer,
    RsiSignalsResponseSerializer, RsiSignalSerializer,
    PullbackResponseSerializer, PullbackResultSerializer,
    SyncTriggerSerializer, StatsOverviewSerializer,
    ShareStructureSerializer, IncomeStatementSerializer, BalanceSheetSerializer,
    CashflowStatementSerializer, DividendSerializer, StockNewsSerializer,
    MacroNewsSerializer,
    StockListResponseSerializer, StockSearchResponseSerializer,
    RpsStockHistoryResponseSerializer, RsiStockHistoryResponseSerializer,
    SectorListResponseSerializer, SectorStocksResponseSerializer,
    FinancialDataResponseSerializer, FinancialSyncResponseSerializer,
)

logger = logging.getLogger("screener.sync")


# ─── Stock endpoints ────────────────────────────────────────────────

@extend_schema(
    summary="股票列表",
    parameters=[
        OpenApiParameter("code", OpenApiTypes.STR, description="按代码模糊筛选"),
        OpenApiParameter("name", OpenApiTypes.STR, description="按名称模糊筛选"),
        OpenApiParameter("skip", OpenApiTypes.INT, description="跳过条数（默认 0）"),
        OpenApiParameter("limit", OpenApiTypes.INT, description="返回条数（默认 100）"),
    ],
    responses={200: StockListResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "stocks": [{"code": "sh.600519", "name": "贵州茅台"}, {"code": "sz.000858", "name": "五粮液"}],
        "total": 5484,
    })],
)
@api_view(['GET'])
def stock_list(request):
    """股票列表"""
    queryset = StockList.objects.all()
    code = request.query_params.get('code')
    name = request.query_params.get('name')
    if code:
        queryset = queryset.filter(code__contains=code)
    if name:
        queryset = queryset.filter(name__contains=name)

    total = queryset.count()
    skip = int(request.query_params.get('skip', 0))
    limit = int(request.query_params.get('limit', 100))
    stocks = queryset[skip:skip + limit]
    return Response({'stocks': StockSerializer(stocks, many=True).data, 'total': total})


@extend_schema(
    summary="股票详情",
    responses={200: StockSerializer, 404: None},
    examples=[OpenApiExample("示例", value={"code": "sh.600519", "name": "贵州茅台"})],
)
@api_view(['GET'])
def stock_detail(request, code):
    """股票详情"""
    try:
        stock = StockList.objects.get(code=code)
    except StockList.DoesNotExist:
        return Response({'detail': '股票不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(StockSerializer(stock).data)


@extend_schema(
    summary="股票历史行情",
    parameters=[
        OpenApiParameter("start_date", OpenApiTypes.STR, required=True, description="起始日期（YYYYMMDD 或 YYYY-MM-DD）"),
        OpenApiParameter("end_date", OpenApiTypes.STR, required=True, description="结束日期（YYYYMMDD 或 YYYY-MM-DD）"),
    ],
    responses={200: StockHistorySerializer, 400: None, 404: None},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519",
        "history": [
            {"date": "20260401", "open": 1480.0, "high": 1492.5, "low": 1478.0, "close": 1486.0,
             "volume": 3250000.0, "amount": 4832.5, "pct_chg": 0.41, "turn": 0.26,
             "pe_ttm": 23.5, "pb_mrq": 8.2},
            {"date": "20260402", "open": 1485.0, "high": 1490.0, "low": 1468.0, "close": 1471.5,
             "volume": 2980000.0, "amount": 4386.0, "pct_chg": -0.98, "turn": 0.24,
             "pe_ttm": 23.3, "pb_mrq": 8.1},
        ],
    })],
)
@api_view(['GET'])
def stock_history(request, code):
    """股票历史行情"""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    if not start_date or not end_date:
        return Response({'detail': '需要 start_date 和 end_date 参数'},
                        status=status.HTTP_400_BAD_REQUEST)

    sd = _parse_date(start_date)
    ed = _parse_date(end_date)
    quotes = DailyQuote.objects.filter(
        code=code, trade_date__gte=sd, trade_date__lte=ed,
    ).order_by('trade_date')

    if not quotes.exists():
        return Response({'detail': '无历史数据'}, status=status.HTTP_404_NOT_FOUND)

    history = [
        {
            'date': q.trade_date.strftime('%Y%m%d'),
            'open': float(q.open) if q.open else None,
            'high': float(q.high) if q.high else None,
            'low': float(q.low) if q.low else None,
            'close': float(q.close) if q.close else None,
            'volume': float(q.volume) if q.volume else None,
            'amount': float(q.amount) if q.amount else None,
            'pct_chg': float(q.pct_chg) if q.pct_chg else None,
            'turn': float(q.turn) if q.turn else None,
            'pe_ttm': float(q.pe_ttm) if q.pe_ttm else None,
            'pb_mrq': float(q.pb_mrq) if q.pb_mrq else None,
        }
        for q in quotes
    ]
    return Response({'code': code, 'history': history})


@extend_schema(
    summary="搜索股票",
    parameters=[
        OpenApiParameter("keyword", OpenApiTypes.STR, description="按代码或名称搜索（最多 20 条）"),
    ],
    responses={200: StockSearchResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "stocks": [{"code": "sh.600519", "name": "贵州茅台"}, {"code": "sz.000858", "name": "五粮液"}],
    })],
)
@api_view(['GET'])
def stock_search(request):
    """搜索股票"""
    keyword = request.query_params.get('keyword', '')
    if not keyword:
        return Response({'stocks': []})
    stocks = StockList.objects.filter(
        Q(code__contains=keyword) | Q(name__contains=keyword)
    )[:20]
    return Response({'stocks': StockSerializer(stocks, many=True).data})


# ─── RPS endpoints ──────────────────────────────────────────────────

@extend_schema(
    summary="RPS 强势股筛选",
    parameters=[
        OpenApiParameter("date", OpenApiTypes.STR, description="目标日期（默认最新）"),
        OpenApiParameter("sector_code", OpenApiTypes.STR, description="板块代码筛选"),
        OpenApiParameter("rps10", OpenApiTypes.FLOAT, description="RPS10 阈值（大于等于）"),
        OpenApiParameter("rps20", OpenApiTypes.FLOAT, description="RPS20 阈值（大于等于）"),
        OpenApiParameter("rps50", OpenApiTypes.FLOAT, description="RPS50 阈值（大于等于）"),
        OpenApiParameter("rps120", OpenApiTypes.FLOAT, description="RPS120 阈值（大于等于）"),
        OpenApiParameter("rps250", OpenApiTypes.FLOAT, description="RPS250 阈值（大于等于）"),
    ],
    responses={200: StrongStocksResponseSerializer, 404: None},
    examples=[OpenApiExample("示例", value={
        "date": "20260424", "count": 42,
        "stocks": [{"code": "sh.600519", "name": "贵州茅台", "sector_name": "白酒",
                     "rps10": 95.2, "rps20": 88.1, "rps50": 92.3, "rps120": 85.7, "rps250": 78.9,
                     "close": 1486.0, "pct_chg": 1.23}],
    })],
)
@api_view(['GET'])
def rps_strong_stocks(request):
    """RPS 强势股筛选"""
    target_date_str = request.query_params.get('date')
    sector_code = request.query_params.get('sector_code')

    target_date = _get_indicator_latest_date(RpsDaily, target_date_str)
    if not target_date:
        return Response({'detail': '无 RPS 数据，请先同步并计算'}, status=status.HTTP_404_NOT_FOUND)

    # Build filters from query params
    rps_qs = RpsDaily.objects.filter(trade_date=target_date)
    for period in [10, 20, 50, 120, 250]:
        threshold = request.query_params.get(f'rps{period}')
        if threshold:
            rps_qs = rps_qs.filter(**{f'rps{period}__gte': float(threshold)})

    if sector_code:
        sector_codes = StockSector.objects.filter(
            sector_code=sector_code
        ).values_list('code', flat=True)
        rps_qs = rps_qs.filter(code__in=sector_codes)

    rps_stocks = rps_qs.select_related()
    codes = list(rps_stocks.values_list('code', flat=True))

    # Build response
    stock_map = {s.code: s for s in StockList.objects.filter(code__in=codes)}
    sector_map = _get_sector_map(codes)
    close_map, pct_map = _get_close_pct(codes, target_date)

    stocks = []
    for rps in rps_stocks:
        stock = stock_map.get(rps.code)
        stocks.append({
            'code': rps.code,
            'name': stock.name if stock else '',
            'sector_name': sector_map.get(rps.code, ''),
            'rps10': float(rps.rps10) if rps.rps10 else None,
            'rps20': float(rps.rps20) if rps.rps20 else None,
            'rps50': float(rps.rps50) if rps.rps50 else None,
            'rps120': float(rps.rps120) if rps.rps120 else None,
            'rps250': float(rps.rps250) if rps.rps250 else None,
            'close': close_map.get(rps.code),
            'pct_chg': pct_map.get(rps.code),
        })

    return Response({
        'date': target_date.strftime('%Y%m%d'),
        'count': len(stocks),
        'stocks': stocks,
    })


@extend_schema(
    summary="个股 RPS 历史",
    parameters=[
        OpenApiParameter("limit", OpenApiTypes.INT, description="返回条数（默认 100）"),
    ],
    responses={200: RpsStockHistoryResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519",
        "history": [{"date": "20260424", "rps10": 95.2, "rps20": 88.1, "rps50": 92.3, "rps120": 85.7, "rps250": 78.9}],
    })],
)
@api_view(['GET'])
def rps_stock_history(request, code):
    """个股 RPS 历史"""
    limit = int(request.query_params.get('limit', 100))
    records = RpsDaily.objects.filter(code=code).order_by('-trade_date')[:limit]
    data = [
        {
            'date': r.trade_date.strftime('%Y%m%d'),
            'rps10': float(r.rps10) if r.rps10 else None,
            'rps20': float(r.rps20) if r.rps20 else None,
            'rps50': float(r.rps50) if r.rps50 else None,
            'rps120': float(r.rps120) if r.rps120 else None,
            'rps250': float(r.rps250) if r.rps250 else None,
        }
        for r in reversed(list(records))
    ]
    return Response({'code': code, 'history': data})


# ─── RSI endpoints ──────────────────────────────────────────────────

@extend_schema(
    summary="RSI 信号扫描",
    parameters=[
        OpenApiParameter("date", OpenApiTypes.STR, description="目标日期（默认最新）"),
        OpenApiParameter("signal_type", OpenApiTypes.STR, description="信号类型（如 golden_cross）"),
        OpenApiParameter("rsi_above_50", OpenApiTypes.BOOL, description="仅返回 RSI14 >= 50"),
        OpenApiParameter("sector_code", OpenApiTypes.STR, description="板块代码筛选"),
    ],
    responses={200: RsiSignalsResponseSerializer, 404: None},
    examples=[OpenApiExample("示例", value={
        "date": "20260424", "count": 15,
        "signals": [{"code": "sh.600519", "name": "贵州茅台", "sector_name": "白酒",
                      "rsi6": 55.2, "rsi14": 62.1, "signal": "golden_cross",
                      "close": 1486.0, "pct_chg": 1.23}],
    })],
)
@api_view(['GET'])
def rsi_signals(request):
    """RSI 信号扫描"""
    target_date_str = request.query_params.get('date')
    signal_type = request.query_params.get('signal_type')
    rsi_above_50 = request.query_params.get('rsi_above_50', '').lower() == 'true'
    sector_code = request.query_params.get('sector_code')

    target_date = _get_indicator_latest_date(RsiDaily, target_date_str)
    if not target_date:
        return Response({'detail': '无 RSI 数据'}, status=status.HTTP_404_NOT_FOUND)

    rsi_qs = RsiDaily.objects.filter(trade_date=target_date)
    if signal_type:
        # Use raw SQL for signal filtering since signal is computed
        rsi_qs = rsi_qs.extra(
            where=["""CASE
                WHEN (SELECT rsi6 FROM rsi_daily r2 WHERE r2.code=rsi_daily.code AND r2.trade_date < %s ORDER BY r2.trade_date DESC LIMIT 1) <=
                     (SELECT rsi14 FROM rsi_daily r3 WHERE r3.code=rsi_daily.code AND r3.trade_date < %s ORDER BY r3.trade_date DESC LIMIT 1)
                    AND rsi6 > rsi14 THEN 'golden_cross'
                ELSE 'none'
            END = %s"""],
            params=[target_date, target_date, signal_type],
        )
    if rsi_above_50:
        rsi_qs = rsi_qs.filter(rsi14__gte=50)
    if sector_code:
        sector_codes = StockSector.objects.filter(
            sector_code=sector_code
        ).values_list('code', flat=True)
        rsi_qs = rsi_qs.filter(code__in=sector_codes)

    rsi_records = list(rsi_qs)
    codes = [r.code for r in rsi_records]

    stock_map = {s.code: s for s in StockList.objects.filter(code__in=codes)}
    sector_map = _get_sector_map(codes)
    close_map, pct_map = _get_close_pct(codes, target_date)

    # Compute signals
    signals = []
    for rsi in rsi_records:
        stock = stock_map.get(rsi.code)
        sig = _compute_rsi_signal(rsi.code, target_date)
        signals.append({
            'code': rsi.code,
            'name': stock.name if stock else '',
            'sector_name': sector_map.get(rsi.code, ''),
            'rsi6': float(rsi.rsi6) if rsi.rsi6 else None,
            'rsi14': float(rsi.rsi14) if rsi.rsi14 else None,
            'signal': sig,
            'close': close_map.get(rsi.code),
            'pct_chg': pct_map.get(rsi.code),
        })

    if signal_type:
        signals = [s for s in signals if s['signal'] == signal_type]

    return Response({
        'date': target_date.strftime('%Y%m%d'),
        'count': len(signals),
        'signals': signals,
    })


@extend_schema(
    summary="个股 RSI 历史",
    parameters=[
        OpenApiParameter("limit", OpenApiTypes.INT, description="返回条数（默认 100）"),
    ],
    responses={200: RsiStockHistoryResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519",
        "history": [{"date": "20260424", "rsi6": 55.2, "rsi14": 62.1}],
    })],
)
@api_view(['GET'])
def rsi_stock_history(request, code):
    """个股 RSI 历史"""
    limit = int(request.query_params.get('limit', 100))
    records = RsiDaily.objects.filter(code=code).order_by('-trade_date')[:limit]
    data = [
        {
            'date': r.trade_date.strftime('%Y%m%d'),
            'rsi6': float(r.rsi6) if r.rsi6 else None,
            'rsi14': float(r.rsi14) if r.rsi14 else None,
        }
        for r in reversed(list(records))
    ]
    return Response({'code': code, 'history': data})


# ─── Sector endpoints ───────────────────────────────────────────────

@extend_schema(
    summary="板块列表",
    parameters=[
        OpenApiParameter("sector_type", OpenApiTypes.STR, description="板块类型筛选"),
    ],
    responses={200: SectorListResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "sectors": [{"sector_code": "BK0477", "sector_name": "白酒", "sector_type": "industry"}],
    })],
)
@api_view(['GET'])
def sector_list(request):
    """板块列表"""
    sector_type = request.query_params.get('sector_type')
    qs = SectorList.objects.all()
    if sector_type:
        qs = qs.filter(sector_type=sector_type)
    return Response({'sectors': SectorListSerializer(qs, many=True).data})


@extend_schema(
    summary="板块成分股",
    responses={200: SectorStocksResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "sector_code": "BK0477", "count": 20,
        "stocks": [{"code": "sh.600519", "name": "贵州茅台"}],
    })],
)
@api_view(['GET'])
def sector_stocks(request, sector_code):
    """板块成分股"""
    mappings = StockSector.objects.filter(sector_code=sector_code)
    codes = [m.code for m in mappings]
    stocks = StockList.objects.filter(code__in=codes)
    return Response({
        'sector_code': sector_code,
        'stocks': StockSerializer(stocks, many=True).data,
        'count': len(codes),
    })


# ─── Pullback endpoint ──────────────────────────────────────────────

@extend_schema(
    summary="强势回调选股扫描",
    description="多级筛选：RPS 高位 → RSI 回调区间 → 站上均线 → 量缩 → 板块过滤",
    parameters=[
        OpenApiParameter("rps_period", OpenApiTypes.INT, description="RPS 周期（默认 10）"),
        OpenApiParameter("rps_threshold", OpenApiTypes.FLOAT, description="RPS 阈值（默认 85）"),
        OpenApiParameter("rsi_period", OpenApiTypes.INT, description="RSI 周期（默认 6）"),
        OpenApiParameter("rsi_min", OpenApiTypes.FLOAT, description="RSI 下限（默认 30）"),
        OpenApiParameter("rsi_max", OpenApiTypes.FLOAT, description="RSI 上限（默认 50）"),
        OpenApiParameter("ma_period", OpenApiTypes.STR, description="均线字段（默认 ma10）"),
        OpenApiParameter("sector_code", OpenApiTypes.STR, description="板块代码筛选"),
        OpenApiParameter("date", OpenApiTypes.STR, description="目标日期（默认最新）"),
        OpenApiParameter("search", OpenApiTypes.STR, description="按代码/名称搜索个股"),
    ],
    responses={200: PullbackResponseSerializer, 404: None},
    examples=[OpenApiExample("示例", value={
        "date": "20260424", "count": 8,
        "stocks": [{"code": "sz.000858", "name": "五粮液", "sector_name": "白酒",
                     "rps_value": 90.5, "rsi_value": 38.2, "ma_type": "ma10", "ma_value": 145.6,
                     "close": 146.2, "pct_chg": -0.52, "pct_chg_5d": 2.31, "pct_chg_10d": -1.15,
                     "volume_ratio": 0.72, "is_pullback": True}],
    })],
)
@api_view(['GET'])
def pullback_scan(request):
    """强势回调选股扫描"""
    rps_period = int(request.query_params.get('rps_period', 10))
    rps_threshold = float(request.query_params.get('rps_threshold', 85))
    rsi_period = int(request.query_params.get('rsi_period', 6))
    rsi_min = float(request.query_params.get('rsi_min', 30))
    rsi_max = float(request.query_params.get('rsi_max', 50))
    ma_period = request.query_params.get('ma_period', 'ma10')
    sector_code = request.query_params.get('sector_code')
    target_date_str = request.query_params.get('date')
    search = request.query_params.get('search')

    target_date = _get_indicator_latest_date(RpsDaily, target_date_str)
    if not target_date:
        return Response({'detail': '无 RPS 数据'}, status=status.HTTP_404_NOT_FOUND)

    rps_field = f'rps{rps_period}'
    rsi_field = f'rsi{rsi_period}'

    # Search mode
    if search:
        codes = list(StockList.objects.filter(
            Q(code__contains=search) | Q(name__contains=search)
        ).values_list('code', flat=True))
        if not codes:
            return Response({'date': target_date.strftime('%Y%m%d'), 'count': 0, 'stocks': []})
        return _build_pullback_response(codes, target_date, rps_field, rsi_field, ma_period, is_pullback=False)

    # Filter pipeline
    # 1. RPS filter
    rps_kwarg = {f'{rps_field}__gte': rps_threshold}
    rps_codes = set(RpsDaily.objects.filter(
        trade_date=target_date, **rps_kwarg
    ).values_list('code', flat=True))
    if not rps_codes:
        return Response({'date': target_date.strftime('%Y%m%d'), 'count': 0, 'stocks': []})

    # 2. RSI filter
    rsi_kwarg = {f'{rsi_field}__gte': rsi_min, f'{rsi_field}__lte': rsi_max}
    rsi_codes = set(RsiDaily.objects.filter(
        trade_date=target_date, **rsi_kwarg
    ).values_list('code', flat=True))
    candidates = rps_codes & rsi_codes
    if not candidates:
        return Response({'date': target_date.strftime('%Y%m%d'), 'count': 0, 'stocks': []})

    # 3. MA filter: close >= ma
    ma_records = MaDaily.objects.filter(
        trade_date=target_date, code__in=candidates
    ).values_list('code', ma_period)
    ma_map = {code: float(val) for code, val in ma_records if val is not None}

    close_records = DailyQuote.objects.filter(
        trade_date=target_date, code__in=candidates
    ).values_list('code', 'close')
    close_ma_map = {code: float(c) for code, c in close_records if c is not None}

    ma_codes = [c for c in candidates if c in ma_map and c in close_ma_map and close_ma_map[c] >= ma_map[c]]
    if not ma_codes:
        return Response({'date': target_date.strftime('%Y%m%d'), 'count': 0, 'stocks': []})

    # 4. Volume shrink filter
    vol_map = dict(DailyQuote.objects.filter(
        trade_date=target_date, code__in=ma_codes
    ).values_list('code', 'volume'))
    avg_vol_map = dict(DailyQuote.objects.filter(
        trade_date__gte=target_date - timedelta(days=9),
        trade_date__lte=target_date,
        code__in=ma_codes,
    ).values('code').annotate(avg_vol=Avg('volume')).values_list('code', 'avg_vol'))

    final_codes = [
        c for c in ma_codes
        if c in vol_map and vol_map[c] is not None
        and c in avg_vol_map and avg_vol_map[c] is not None
        and avg_vol_map[c] > 0 and vol_map[c] < avg_vol_map[c]
    ]

    # 5. Sector filter
    if sector_code and final_codes:
        sector_codes = set(StockSector.objects.filter(
            sector_code=sector_code
        ).values_list('code', flat=True))
        final_codes = [c for c in final_codes if c in sector_codes]

    if not final_codes:
        return Response({'date': target_date.strftime('%Y%m%d'), 'count': 0, 'stocks': []})

    return _build_pullback_response(final_codes, target_date, rps_field, rsi_field, ma_period, is_pullback=True)


# ─── Sync endpoints ─────────────────────────────────────────────────

@extend_schema(
    summary="触发股票列表同步",
    request=None,
    responses={200: SyncTriggerSerializer},
    examples=[OpenApiExample("示例", value={"status": "started", "command": "sync_stock_list"})],
)
@api_view(['POST'])
def sync_stock_list_trigger(request):
    """触发股票列表同步"""
    _run_async_command('sync_stock_list')
    return Response({'status': 'started', 'command': 'sync_stock_list'})


@extend_schema(
    summary="触发日线数据同步",
    request=None,
    responses={200: SyncTriggerSerializer},
    examples=[OpenApiExample("示例", value={"status": "started", "command": "sync_daily_quotes"})],
)
@api_view(['POST'])
def sync_daily_quotes_trigger(request):
    """触发日线数据同步"""
    _run_async_command('sync_daily_quotes')
    return Response({'status': 'started', 'command': 'sync_daily_quotes'})


@extend_schema(
    summary="触发板块数据同步",
    request=None,
    responses={200: SyncTriggerSerializer},
    examples=[OpenApiExample("示例", value={"status": "started", "command": "sync_sectors"})],
)
@api_view(['POST'])
def sync_sectors_trigger(request):
    """触发板块数据同步"""
    _run_async_command('sync_sectors')
    return Response({'status': 'started', 'command': 'sync_sectors'})


@extend_schema(
    summary="触发完整流水线（同步+计算）",
    request=None,
    responses={200: SyncTriggerSerializer},
    examples=[OpenApiExample("示例", value={"status": "started", "command": "run_pipeline"})],
)
@api_view(['POST'])
def sync_pipeline_trigger(request):
    """触发完整流水线（同步+计算）"""
    _run_async_command('run_pipeline')
    return Response({'status': 'started', 'command': 'run_pipeline'})


# ─── Stats endpoint ─────────────────────────────────────────────────

@extend_schema(
    summary="总览统计",
    responses={200: StatsOverviewSerializer},
    examples=[OpenApiExample("示例", value={
        "stock_count": 5484, "quote_count": 15800000,
        "latest_trade_date": "20260424", "rps_latest_date": "20260424",
        "rsi_latest_date": "20260424", "ma_latest_date": "20260424",
    })],
)
@api_view(['GET'])
def stats_overview(request):
    """总览统计"""
    stock_count = StockList.objects.count()
    quote_count = DailyQuote.objects.count()
    quotes_latest = DailyQuote.objects.aggregate(m=Max('trade_date'))['m']
    rps_latest = RpsDaily.objects.aggregate(m=Max('trade_date'))['m']
    rsi_latest = RsiDaily.objects.aggregate(m=Max('trade_date'))['m']
    ma_latest = MaDaily.objects.aggregate(m=Max('trade_date'))['m']

    return Response({
        'stock_count': stock_count,
        'quote_count': quote_count,
        'latest_trade_date': quotes_latest.strftime('%Y%m%d') if quotes_latest else None,
        'rps_latest_date': rps_latest.strftime('%Y%m%d') if rps_latest else None,
        'rsi_latest_date': rsi_latest.strftime('%Y%m%d') if rsi_latest else None,
        'ma_latest_date': ma_latest.strftime('%Y%m%d') if ma_latest else None,
    })


# ─── Helpers ────────────────────────────────────────────────────────

def _parse_date(date_str: str) -> date_type:
    clean = date_str.replace('-', '')
    return date_type(int(clean[:4]), int(clean[4:6]), int(clean[6:8]))


def _get_indicator_latest_date(model, date_str=None):
    if date_str:
        target = _parse_date(date_str)
        return model.objects.filter(trade_date__lte=target).aggregate(
            m=Max('trade_date')
        )['m']
    return model.objects.aggregate(m=Max('trade_date'))['m']


def _get_sector_map(codes):
    mappings = StockSector.objects.filter(
        code__in=codes
    ).select_related('sector_code')
    sector_map = {}
    for m in StockSector.objects.filter(code__in=codes).select_related():
        try:
            sl = SectorList.objects.get(sector_code=m.sector_code)
            if m.code not in sector_map:
                sector_map[m.code] = sl.sector_name
        except SectorList.DoesNotExist:
            pass
    return sector_map


def _get_close_pct(codes, target_date):
    quotes = DailyQuote.objects.filter(
        trade_date=target_date, code__in=codes
    ).values_list('code', 'close', 'pct_chg')
    close_map = {}
    pct_map = {}
    for code, close, pct in quotes:
        if close is not None:
            close_map[code] = float(close)
        if pct is not None:
            pct_map[code] = float(pct)
    return close_map, pct_map


def _compute_rsi_signal(code, target_date):
    """计算 RSI 信号"""
    from stocks.services.rsi_engine import detect_signals_for_stock
    records = list(RsiDaily.objects.filter(
        code=code, trade_date__lte=target_date
    ).order_by('-trade_date')[:3])
    if len(records) < 2:
        return 'none'
    records.reverse()
    dates = [r.trade_date for r in records]
    rsi6 = [float(r.rsi6) if r.rsi6 else 0 for r in records]
    rsi14 = [float(r.rsi14) if r.rsi14 else 0 for r in records]
    return detect_signals_for_stock(dates, rsi6, rsi14)


def _build_pullback_response(codes, target_date, rps_field, rsi_field, ma_col, is_pullback=False):
    """构建回踩筛选响应"""
    code_set = set(codes)

    # RPS
    rps_records = RpsDaily.objects.filter(trade_date=target_date, code__in=code_set)
    rps_map = {}
    for r in rps_records:
        val = getattr(r, rps_field, None)
        if val is not None:
            rps_map[r.code] = float(val)

    # RSI
    rsi_records = RsiDaily.objects.filter(trade_date=target_date, code__in=code_set)
    rsi_map = {}
    for r in rsi_records:
        val = getattr(r, rsi_field, None)
        if val is not None:
            rsi_map[r.code] = float(val)

    # MA
    ma_records = MaDaily.objects.filter(trade_date=target_date, code__in=code_set)
    ma_map = {}
    for r in ma_records:
        val = getattr(r, ma_col, None)
        if val is not None:
            ma_map[r.code] = float(val)

    # Close, pct, volume
    close_map, pct_map = _get_close_pct(codes, target_date)
    vol_map = dict(DailyQuote.objects.filter(
        trade_date=target_date, code__in=code_set
    ).values_list('code', 'volume'))
    avg_vol_map = dict(DailyQuote.objects.filter(
        trade_date__gte=target_date - timedelta(days=9),
        trade_date__lte=target_date,
        code__in=code_set,
    ).values('code').annotate(avg_vol=Avg('volume')).values_list('code', 'avg_vol'))

    # Multi-day returns
    returns_5d = _get_multi_day_returns(codes, target_date, 5)
    returns_10d = _get_multi_day_returns(codes, target_date, 10)

    # Stock info & sector
    stock_map = {s.code: s for s in StockList.objects.filter(code__in=code_set)}
    sector_map = _get_sector_map(codes)

    stocks = []
    for code in codes:
        stock = stock_map.get(code)
        vol = vol_map.get(code)
        avg = avg_vol_map.get(code)
        vol_ratio = round(float(vol) / float(avg), 2) if (vol and avg and float(avg) > 0) else None

        stocks.append({
            'code': code,
            'name': stock.name if stock else '',
            'sector_name': sector_map.get(code, ''),
            'rps_value': rps_map.get(code),
            'rsi_value': rsi_map.get(code),
            'ma_type': ma_col,
            'ma_value': ma_map.get(code),
            'close': close_map.get(code),
            'pct_chg': pct_map.get(code),
            'pct_chg_5d': returns_5d.get(code),
            'pct_chg_10d': returns_10d.get(code),
            'volume_ratio': vol_ratio,
            'is_pullback': is_pullback,
        })

    return Response({
        'date': target_date.strftime('%Y%m%d'),
        'count': len(stocks),
        'stocks': stocks,
    })


def _get_multi_day_returns(codes, target_date, days):
    """计算 N 日涨跌幅"""
    trading_dates = list(DailyQuote.objects.filter(
        trade_date__lte=target_date
    ).values_list('trade_date', flat=True).distinct().order_by('-trade_date')[:days + 1])

    if len(trading_dates) <= days:
        return {code: None for code in codes}

    past_date = trading_dates[days]
    today_map = dict(DailyQuote.objects.filter(
        trade_date=target_date, code__in=codes
    ).values_list('code', 'close'))
    past_map = dict(DailyQuote.objects.filter(
        trade_date=past_date, code__in=codes
    ).values_list('code', 'close'))

    result = {}
    for code in codes:
        c_today = today_map.get(code)
        c_past = past_map.get(code)
        if c_today and c_past and float(c_past) > 0:
            result[code] = round((float(c_today) - float(c_past)) / float(c_past) * 100, 2)
        else:
            result[code] = None
    return result


def _run_async_command(command_name):
    """在后台线程中运行 management command"""
    def _run():
        from django.core.management import call_command
        call_command(command_name)

    t = threading.Thread(target=_run, daemon=True)
    t.start()


# ─── Financial Data endpoints ─────────────────────────────────────────

@extend_schema(
    summary="查询利润表",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519", "count": 100,
        "data": [{"code": "sh.600519", "report_date": "2025-09-30", "report_type": "Q3",
                  "total_revenue": 130903889634.88, "revenue": 128453707655.86,
                  "total_cogs": 41426154052.85, "cogs": 11183972073.77,
                  "gross_profit": 117269735582.09, "operating_profit": 89489694566.48,
                  "total_profit": 89403444454.68, "net_income": 66898804746.17,
                  "net_income_parent": 64626746712.18, "eps": 51.53, "diluted_eps": 51.53}],
    })],
)
@api_view(['GET'])
def financial_income_statement(request, code):
    """查询利润表"""
    from stocks.services.financial_data import fetch_income_statement
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_income_statement(code, refresh=refresh)
    return Response({'code': code, 'count': len(rows), 'data': rows})


@extend_schema(
    summary="查询资产负债表",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519", "count": 100,
        "data": [{"code": "sh.600519", "report_date": "2025-09-30", "report_type": "Q3",
                  "total_assets": 304738184929.86, "total_current_assets": 256587161700.86,
                  "total_non_current_assets": 48151023229.0, "total_liabilities": 39033160057.01,
                  "total_current_liabilities": 38763379268.53, "total_non_current_liabilities": 269780788.48,
                  "total_equity": 265705024872.85, "equity_parent": 257069964386.23,
                  "cash": 51753057846.45, "accounts_receivable": 25617037.29,
                  "inventory": 43759634446.08, "short_term_debt": None, "long_term_debt": None}],
    })],
)
@api_view(['GET'])
def financial_balance_sheet(request, code):
    """查询资产负债表"""
    from stocks.services.financial_data import fetch_balance_sheet
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_balance_sheet(code, refresh=refresh)
    return Response({'code': code, 'count': len(rows), 'data': rows})


@extend_schema(
    summary="查询现金流量表",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519", "count": 96,
        "data": [{"code": "sh.600519", "report_date": "2025-09-30", "report_type": "Q3",
                  "ocf": 38196802155.27, "icf": -5423368095.74, "fcf": -43243803506.28,
                  "net_change_cash": -10467626915.55, "capex": 2794491843.78}],
    })],
)
@api_view(['GET'])
def financial_cashflow_statement(request, code):
    """查询现金流量表"""
    from stocks.services.financial_data import fetch_cashflow_statement
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_cashflow_statement(code, refresh=refresh)
    return Response({'code': code, 'count': len(rows), 'data': rows})


@extend_schema(
    summary="查询股本结构",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519", "count": 34,
        "data": [{"code": "sh.600519", "trade_date": "2025-06-30",
                  "total_share": 1256197860, "float_share": 1256197860}],
    })],
)
@api_view(['GET'])
def financial_share_structure(request, code):
    """查询股本结构"""
    from stocks.services.financial_data import fetch_share_structure
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_share_structure(code, refresh=refresh)
    return Response({'code': code, 'count': len(rows), 'data': rows})


@extend_schema(
    summary="查询分红数据",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519", "count": 37,
        "data": [
            {"code": "sh.600519", "ex_date": "2024-07-05", "div_type": "cash", "div_amount": 30.87},
            {"code": "sh.600519", "ex_date": "2002-07-25", "div_type": "convert", "div_amount": 1.0},
        ],
    })],
)
@api_view(['GET'])
def financial_dividend(request, code):
    """查询分红"""
    from stocks.services.financial_data import fetch_dividend
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_dividend(code, refresh=refresh)
    return Response({'code': code, 'count': len(rows), 'data': rows})


@extend_schema(
    summary="查询个股新闻",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "code": "sh.600519", "count": 10,
        "data": [{"id": 1, "title": "贵州茅台：截至3月底累计回购股份79.42万股",
                  "content": "贵州茅台公告称...", "source": "南方财经网",
                  "url": "http://finance.eastmoney.com/a/xxx.html",
                  "pub_date": "2026-04-02 18:15:47", "related_codes": "sh.600519"}],
    })],
)
@api_view(['GET'])
def financial_stock_news(request, code):
    """查询个股新闻"""
    from stocks.services.financial_data import fetch_stock_news
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_stock_news(code, refresh=refresh)
    return Response({'code': code, 'count': len(rows), 'data': rows})


@extend_schema(
    summary="查询宏观新闻",
    parameters=[
        OpenApiParameter("refresh", OpenApiTypes.STR, description="传 1 强制从 akshare 重新拉取"),
    ],
    responses={200: FinancialDataResponseSerializer},
    examples=[OpenApiExample("示例", value={
        "count": 13,
        "data": [{"id": 1, "title": "一季度铁路投资稳步增长 客运量创新高",
                  "content": "据国家统计局...", "source": "CCTV",
                  "url": "", "pub_date": "2026-04-12", "category": "economic_data"}],
    })],
)
@api_view(['GET'])
def financial_macro_news(request):
    """查询宏观新闻"""
    from stocks.services.financial_data import fetch_macro_news
    refresh = request.query_params.get('refresh', '') == '1'
    rows = fetch_macro_news(refresh=refresh)
    return Response({'count': len(rows), 'data': rows})


@extend_schema(
    summary="按股票同步财务数据",
    description="data_type 可选: income-statement, balance-sheet, cashflow-statement, share-structure, dividend, stock-news, macro-news",
    request={"application/json": {"type": "object", "properties": {"code": {"type": "string", "description": "股票代码（macro-news 可不传）"}}}},
    responses={200: FinancialSyncResponseSerializer, 400: None},
    examples=[OpenApiExample("示例", value={"status": "ok", "count": 100})],
)
@api_view(['POST'])
def financial_sync(request, data_type):
    """按股票同步财务数据"""
    code = request.data.get('code')
    if not code and data_type != 'macro-news':
        return Response({'detail': '需要 code 参数'}, status=status.HTTP_400_BAD_REQUEST)

    from stocks.services import financial_data as fd

    func_map = {
        'income-statement': fd.fetch_income_statement,
        'balance-sheet': fd.fetch_balance_sheet,
        'cashflow-statement': fd.fetch_cashflow_statement,
        'share-structure': fd.fetch_share_structure,
        'dividend': fd.fetch_dividend,
        'stock-news': fd.fetch_stock_news,
        'macro-news': fd.fetch_macro_news,
    }

    func = func_map.get(data_type)
    if not func:
        return Response({'detail': f'不支持的数据类型: {data_type}'}, status=status.HTTP_400_BAD_REQUEST)

    if data_type == 'macro-news':
        rows = func(refresh=True)
    else:
        rows = func(code, refresh=True)

    return Response({'status': 'ok', 'count': len(rows)})
