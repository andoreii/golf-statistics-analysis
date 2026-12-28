with holes as (
    select
        putts,
        case
            when first_putt_distance_ft < 5 then 1
            when first_putt_distance_ft < 10 then 2
            when first_putt_distance_ft < 20 then 3
            when first_putt_distance_ft < 30 then 4
            else 5
        end as sort_order
    from {{ ref('fct_hole') }}
    where first_putt_distance_ft is not null and putts > 0
)

select
    ['Under 5 ft', '5 to 9 ft', '10 to 19 ft', '20 to 29 ft', '30 ft or more'][ordinal(sort_order)] as band,
    sort_order,
    count(*) as holes,
    countif(putts = 1) / count(*) as one_putt_share,
    countif(putts = 2) / count(*) as two_putt_share,
    countif(putts >= 3) / count(*) as three_plus_share,
    avg(putts) as avg_putts
from holes
group by sort_order
