{{ config(materialized='ephemeral') }}

-- every recorded full shot and what it was aimed at. A par 3 tee shot is aimed at the green.
with holes as (
    select hole.*, dim_hole.par, dim_hole.yardage
    from {{ ref('fct_hole') }} as hole
    inner join {{ ref('dim_hole') }} as dim_hole using (tee_id, hole_number)
),

shots as (
    select
        if(par = 3, 'green', 'tee') as shot,
        tee_result as result_code,
        tee_club as club_code,
        if(par = 3, yardage, null) as distance_yds
    from holes
    union all
    select 'green', approach_result, approach_club, approach_distance_yds
    from holes
    where par > 3
)

select
    shots.shot,
    shots.club_code,
    shots.distance_yds,
    result.direction,
    case
        when not result.is_playable then 'out'
        when result.landed = 'rough_or_other' then 'rough'
        when result.landed = 'bunker' then 'bunker'
        else 'good'
    end as landing,
    result.direction = 'on_target' as is_hit
from shots
inner join {{ ref('dim_shot_result') }} as result using (result_code)
