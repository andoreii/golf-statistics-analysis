with played as (
    select tee.course_name, hole.hole_number, count(*) as times_played, avg(hole.to_par) as avg_to_par
    from {{ ref('fct_hole') }} as hole
    inner join {{ ref('dim_tee') }} as tee using (tee_id)
    group by 1, 2
),

most_played_tee as (
    select tee.course_name, played.tee_id
    from {{ ref('fct_round') }} as played
    inner join {{ ref('dim_tee') }} as tee using (tee_id)
    group by 1, 2
    qualify row_number() over (partition by tee.course_name order by count(*) desc, played.tee_id) = 1
)

select
    played.course_name,
    played.hole_number,
    hole.par,
    hole.hcp_index,
    hole.yardage,
    played.times_played,
    played.avg_to_par
from played
inner join most_played_tee using (course_name)
inner join {{ ref('dim_hole') }} as hole
    on most_played_tee.tee_id = hole.tee_id
    and played.hole_number = hole.hole_number
