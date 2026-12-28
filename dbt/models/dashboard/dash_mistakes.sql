-- how often each mistake in ml/simulate.py happens, on the same holes it uses
with totals as (
    select
        count(*) as holes,
        countif(hole.is_three_putt) as three_putts,
        sum(hole.penalties) as penalties,
        countif(not hole.is_gir) as greens_missed,
        countif(not hole.is_fairway_hit) as fairways_missed,
        countif(not hole.is_scramble) as failed_up_and_downs
    from {{ ref('fct_hole') }} as hole
    inner join {{ ref('fct_round') }} as played using (round_id)
    where played.tracking_level = 'full' and hole.putts is not null and hole.penalties is not null
)

select scenario, 18 * mistakes / holes as per_18, holes
from totals
unpivot (mistakes for scenario in (
    three_putts as 'fewer three-putts',
    penalties as 'fewer penalties',
    greens_missed as 'more greens hit',
    fairways_missed as 'more fairways hit',
    failed_up_and_downs as 'more up-and-downs'
))
