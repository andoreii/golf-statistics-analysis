with holes as (
    select
        round_id,
        count(*) as holes_recorded,
        sum(strokes) as strokes,
        sum(strokes - to_par) as par,
        sum(to_par) as to_par,
        -- a total with holes missing would look like a good round, so it stays empty
        if(countif(putts is null) = 0, sum(putts), null) as putts,
        if(countif(penalties is null) = 0, sum(penalties), null) as penalties,
        avg(cast(is_gir as int64)) as gir_pct,
        avg(cast(is_fairway_hit as int64)) as fairway_pct,
        if(countif(putts is null) = 0, countif(is_three_putt), null) as three_putts
    from {{ ref('fct_hole') }}
    group by round_id
),

rounds as (
    select *, if(segment = 'full', 18, 9) as holes_expected
    from {{ ref('stg_round') }}
)

select
    round_id,
    rounds.date_key,
    rounds.tee_id,
    rounds.segment,
    rounds.tracking_level,
    rounds.weather,
    rounds.temperature_f,
    rounds.wind_mph,
    rounds.course_condition,
    rounds.holes_expected,
    coalesce(holes.holes_recorded, 0) as holes_recorded,
    coalesce(holes.holes_recorded, 0) = rounds.holes_expected as is_complete,
    holes.strokes,
    holes.par,
    holes.to_par,
    holes.putts,
    holes.penalties,
    holes.gir_pct,
    holes.fairway_pct,
    holes.three_putts
from rounds
left join holes using (round_id)
