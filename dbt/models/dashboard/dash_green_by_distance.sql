with bands as (
    select
        div(distance_yds, 20) * 20 as from_yards,
        count(*) as shots,
        countif(is_hit) as greens_hit,
        countif(is_hit) / count(*) as hit_rate
    from {{ ref('shots') }}
    where shot = 'green' and distance_yds is not null
    group by from_yards
),

-- 95% Wilson interval, which stays sensible with few shots or rates near 0 and 1
wilson as (
    select
        *,
        (hit_rate + pow(1.96, 2) / (2 * shots)) / (1 + pow(1.96, 2) / shots) as middle,
        1.96 * sqrt(hit_rate * (1 - hit_rate) / shots + pow(1.96, 2) / (4 * pow(shots, 2)))
            / (1 + pow(1.96, 2) / shots) as margin
    from bands
)

select
    from_yards,
    format('%d to %d', from_yards, from_yards + 19) as label,
    shots,
    greens_hit,
    hit_rate,
    -- rounding can land a hair outside 0 to 1
    greatest(middle - margin, 0) as low,
    least(middle + margin, 1) as high
from wilson
