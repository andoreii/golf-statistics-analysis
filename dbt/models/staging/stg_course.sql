select course_id, name as course_name, city, region, country
from {{ source('raw', 'course') }}
