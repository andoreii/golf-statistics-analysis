select
    count(*) as total_rounds,
    sum(played.holes_recorded) as total_holes,
    min(played.date_key) as first_day,
    max(played.date_key) as last_day,
    logical_and(starts_with(tee.course_name, 'Sample')) as is_made_up
from {{ ref('fct_round') }} as played
inner join {{ ref('dim_tee') }} as tee using (tee_id)
