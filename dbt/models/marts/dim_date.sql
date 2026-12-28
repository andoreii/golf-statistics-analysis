with days as (
    select date_key
    from unnest(generate_date_array(
        (select min(date_key) from {{ ref('stg_round') }}),
        (select max(date_key) from {{ ref('stg_round') }})
    )) as date_key
)

select
    date_key,
    extract(year from date_key) as year,
    extract(month from date_key) as month,
    -- shortcut: northern hemisphere seasons, change if rounds are played south of the equator
    case
        when extract(month from date_key) in (3, 4, 5) then 'spring'
        when extract(month from date_key) in (6, 7, 8) then 'summer'
        when extract(month from date_key) in (9, 10, 11) then 'autumn'
        else 'winter'
    end as season
from days
