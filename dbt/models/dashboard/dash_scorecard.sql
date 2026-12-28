-- an average round as 18 whole holes, sorted from best to worst, for the scorecard drawing
with parts as (
    select *, floor(per_18) as whole, sum(floor(per_18)) over (partition by period) as given
    from {{ ref('dash_score_mix') }}
    where period != 'all'
),

-- the holes left after rounding down go to the biggest leftovers, so every round has exactly 18
allotted as (
    select
        period,
        result,
        sort_order,
        cast(whole as int64)
        + if(row_number() over (partition by period order by per_18 - whole desc, sort_order) <= 18 - given, 1, 0) as holes
    from parts
)

select
    period,
    row_number() over (partition by period order by sort_order, n) as spot,
    result,
    sort_order,
    holes
from allotted
cross join unnest(generate_array(1, holes)) as n
