{{ config(materialized='ephemeral') }}

-- every total that has to add up, for the test in _dashboard.yml
with totals as (
    select 'score mix, ' || period as total, sum(per_18) as actual, 18 as expected
    from {{ ref('dash_score_mix') }}
    group by period
    union all
    select 'misses, ' || shot, sum(share), 1
    from {{ ref('dash_misses') }}
    group by shot
    union all
    select 'par ' || par, birdie_or_better_share + par_share + bogey_share + double_or_worse_share, 1
    from {{ ref('dash_by_par') }}
    union all
    select 'club, ' || role || ' ' || club_code, hit_rate + left_share + right_share + short_share + long_share, 1
    from {{ ref('dash_clubs') }}
    union all
    select 'putts, ' || band, one_putt_share + two_putt_share + three_plus_share, 1
    from {{ ref('dash_putting') }}
    union all
    select
        'strokes split',
        sum(strokes_per_18),
        (select 18 * avg(to_par) from {{ ref('fct_hole') }} where putts is not null and penalties is not null)
    from {{ ref('dash_strokes_split') }}
    where period = 'all'
)

select *, coalesce(abs(actual - expected) < 0.000001, false) as adds_up
from totals
