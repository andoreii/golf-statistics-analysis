select course_id, hole_number, par, hcp_index
from {{ source('raw', 'course_hole') }}
