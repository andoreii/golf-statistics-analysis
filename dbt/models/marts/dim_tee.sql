select
    tee.tee_id,
    course.course_name,
    course.city,
    course.region,
    course.country,
    tee.tee_name,
    tee.course_rating,
    tee.slope_rating,
    yards.total_yardage
from {{ ref('stg_tee') }} as tee
left join {{ ref('stg_course') }} as course using (course_id)
left join (
    select tee_id, sum(yardage) as total_yardage
    from {{ ref('stg_tee_hole') }}
    group by tee_id
) as yards using (tee_id)
