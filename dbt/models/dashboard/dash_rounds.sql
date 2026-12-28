with holes as (
    select
        round_id,
        -- unknown, not zero, when putts were not recorded
        if(countif(is_gir is null) = 0, countif(is_gir), null) as greens_hit,
        countif(to_par < 0) as birdies_or_better,
        countif(to_par = 0) as pars,
        countif(to_par = 1) as bogeys,
        countif(to_par > 1) as doubles_or_worse
    from {{ ref('fct_hole') }}
    group by round_id
)

select
    played.round_id,
    played.date_key as played_on,
    tee.course_name,
    tee.tee_name,
    played.tracking_level,
    played.strokes,
    played.par,
    played.to_par,
    played.putts,
    played.penalties,
    holes.greens_hit,
    holes.birdies_or_better,
    holes.pars,
    holes.bogeys,
    holes.doubles_or_worse,
    if(count(*) over last_10 = 10, avg(played.to_par) over last_10, null) as average_last_10
from {{ ref('fct_round') }} as played
inner join {{ ref('dim_tee') }} as tee using (tee_id)
inner join holes using (round_id)
where played.is_complete and played.segment = 'full'
window last_10 as (
    order by played.date_key, played.round_id
    rows between 9 preceding and current row
)
