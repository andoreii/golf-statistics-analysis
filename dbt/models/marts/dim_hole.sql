select
    tee_hole.tee_id,
    tee_hole.hole_number,
    course_hole.par,
    course_hole.hcp_index,
    tee_hole.yardage,
    case
        when tee_hole.yardage < 150 then '0-149'
        when tee_hole.yardage < 200 then '150-199'
        when tee_hole.yardage < 350 then '200-349'
        when tee_hole.yardage < 400 then '350-399'
        when tee_hole.yardage < 450 then '400-449'
        when tee_hole.yardage < 500 then '450-499'
        else '500+'
    end as yardage_band
from {{ ref('stg_tee_hole') }} as tee_hole
inner join {{ ref('stg_tee') }} as tee using (tee_id)
left join {{ ref('stg_course_hole') }} as course_hole
    on tee.course_id = course_hole.course_id
    and tee_hole.hole_number = course_hole.hole_number
