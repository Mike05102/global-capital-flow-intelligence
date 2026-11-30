"""Published market schedules used for freshness, never for assigning a data timestamp."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo('America/New_York')
FRANKFURT = ZoneInfo('Europe/Berlin')
NYSE = 'https://www.nyse.com/trade/hours-calendars'
TARGET = 'https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html'
NYSE_HOLIDAYS = {
    2026: '01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25'.split(),
    2027: '01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24'.split(),
    2028: '01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25'.split(),
}
NYSE_EARLY = {
    2026: '11-27 12-24'.split(),
    2027: '11-26'.split(),
    2028: '07-03 11-24'.split(),
}
TARGET_EASTER = {2026: ('04-03','04-06'),2027: ('03-26','03-29'),2028: ('04-14','04-17')}


def closed_at(day, market):
    if day.weekday()>=5:
        return None
    month_day=day.isoformat()[5:]
    if market=='nyse':
        if day.year not in NYSE_HOLIDAYS or month_day in NYSE_HOLIDAYS[day.year]:
            return None
        return datetime.combine(day,time(13 if month_day in NYSE_EARLY[day.year] else 16),NEW_YORK)
    if day.year not in TARGET_EASTER or month_day in (*TARGET_EASTER[day.year],'01-01','05-01','12-25','12-26'):
        return None
    return datetime.combine(day,time(16),FRANKFURT)


def expected(market, now, observed):
    zone=NEW_YORK if market=='nyse' else FRANKFURT
    local=now.astimezone(zone).date()
    closed=[stamp for offset in range(15) if (stamp:=closed_at(local-timedelta(days=offset),market)) and stamp<=now]
    following=next((stamp for offset in range(10) if (stamp:=closed_at(local+timedelta(days=offset),market)) and stamp>now),None)
    lag=None
    if observed and closed:
        day=date.fromisoformat(observed)
        last=closed[0].date()
        if 0<=(last-day).days<=366 and day.year in NYSE_HOLIDAYS and last.year in NYSE_HOLIDAYS:
            lag=sum(bool(closed_at(day+timedelta(days=offset),market)) for offset in range(1,(last-day).days+1))
        elif day>last:
            lag=0
    return {'latest_expected':closed[0].date().isoformat() if closed else None,
            'next_session':following.date().isoformat() if following else None,
            'session_lag':lag,'closed_today':local.year in NYSE_HOLIDAYS and closed_at(local,market) is None}
