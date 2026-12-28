select
    tee.course_name,
    tee.tee_name,
    count(*) as rounds,
    avg(played.strokes) as avg_strokes,
    avg(played.to_par) as avg_to_par,
    min(played.to_par) as best_to_par,
    cast(tee.course_rating as float64) as course_rating,
    tee.slope_rating,
    tee.total_yardage
from {{ ref('fct_round') }} as played
inner join {{ ref('dim_tee') }} as tee using (tee_id)
where played.is_complete and played.segment = 'full'
group by tee.course_name, tee.tee_name, tee.course_rating, tee.slope_rating, tee.total_yardage
