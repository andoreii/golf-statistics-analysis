with days as (
    select min(date_key) as first_day, max(date_key) as last_day
    from {{ ref('fct_hole') }}
),

-- the two 12-month periods overlap until there are two years of rounds
periods as (
    select 'all' as period, first_day, last_day from days
    union all
    select 'first_12_months', first_day, date_sub(date_add(first_day, interval 1 year), interval 1 day) from days
    union all
    select 'last_12_months', date_add(date_sub(last_day, interval 1 year), interval 1 day), last_day from days
),

results as (
    select result, position
    from unnest(['Birdie or better', 'Par', 'Bogey', 'Double bogey or worse']) as result
        with offset as position
),

-- starts from every result, so one that never happened shows as 0
counts as (
    select
        periods.period,
        results.result,
        results.position + 1 as sort_order,
        countif(least(greatest(hole.to_par, -1), 2) + 1 = results.position) as holes
    from periods
    inner join {{ ref('fct_hole') }} as hole
        on hole.date_key between periods.first_day and periods.last_day
    cross join results
    group by 1, 2, 3
)

select *, 18 * holes / sum(holes) over (partition by period) as per_18
from counts
