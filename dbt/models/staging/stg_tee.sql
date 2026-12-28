select tee_id, course_id, name as tee_name, course_rating, slope_rating
from {{ source('raw', 'tee') }}
