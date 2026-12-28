-- only holes with both putts and penalties, where the three parts add up to the score over par
with holes as (
    select date_key, lost_reaching_green, lost_penalties, lost_putting
    from {{ ref('fct_hole') }}
    where lost_putting is not null
),

periods as (
    select 'all' as period, * from holes
    union all
    select format_date('%Y-Q%Q', date_key), * from holes
),

totals as (
    select
        period,
        18 * avg(lost_reaching_green) as reaching_green,
        18 * avg(lost_penalties) as penalties,
        18 * avg(lost_putting) as putting,
        count(*) as holes
    from periods
    group by period
)

select
    period,
    category,
    case category when 'Getting to the green' then 1 when 'Penalties' then 2 else 3 end as sort_order,
    strokes_per_18,
    holes
from totals
unpivot (strokes_per_18 for category in (
    reaching_green as 'Getting to the green', penalties as 'Penalties', putting as 'Putting'
))
