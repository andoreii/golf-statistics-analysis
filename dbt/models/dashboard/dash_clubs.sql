with shots as (
    select *, percentile_cont(distance_yds, 0.5) over (partition by shot, club_code) as typical_yards
    from {{ ref('shots') }}
)

select
    shots.shot as role,
    shots.club_code,
    club.name as club_name,
    club.sort_order,
    count(*) as shots,
    any_value(shots.typical_yards) as typical_yards,
    countif(shots.is_hit) as hits,
    countif(shots.is_hit) / count(*) as hit_rate,
    countif(shots.direction = 'left') / count(*) as left_share,
    countif(shots.direction = 'right') / count(*) as right_share,
    countif(shots.direction = 'short') / count(*) as short_share,
    countif(shots.direction = 'long') / count(*) as long_share,
    -- also counted in the direction it went, so this overlaps the four above
    countif(shots.landing = 'out') / count(*) as out_share
from shots
inner join {{ ref('dim_club') }} as club using (club_code)
group by 1, 2, 3, 4
