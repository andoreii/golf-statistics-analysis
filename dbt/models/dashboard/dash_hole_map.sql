-- the two hole drawings: the ground, one dot for every 1 in 100 shots, and the share that went each way
with parts as (
    select *, 100 * share - floor(100 * share) as leftover, sum(floor(100 * share)) over (partition by shot) as given
    from {{ ref('dash_misses') }}
),

allotted as (
    select
        shot,
        direction,
        landing,
        floor(100 * share)
        + if(row_number() over (partition by shot order by leftover desc, direction, landing) <= 100 - given, 1, 0) as dots
    from parts
),

sides as (
    select shot, direction, sum(shots) as shots, sum(share) as share
    from {{ ref('dash_misses') }}
    group by shot, direction
)

select shot, 'ground' as kind, shape as item, path, x, y, cast(null as string) as direction,
    cast(null as string) as landing, cast(null as int64) as shots, cast(null as float64) as share
from {{ ref('hole_shapes') }}

union all

select slots.shot, 'dot', concat(slots.direction, ' ', slots.landing, ' ', slots.slot), slots.slot, slots.x, slots.y,
    slots.direction, slots.landing, sides.shots, sides.share
from {{ ref('hole_slots') }} as slots
inner join allotted
    on slots.shot = allotted.shot and slots.direction = allotted.direction
    and slots.landing = allotted.landing and slots.slot <= allotted.dots
inner join sides on slots.shot = sides.shot and slots.direction = sides.direction

union all

select slots.shot, 'label', slots.direction, 1, slots.x, slots.y, slots.direction, 'label', sides.shots, sides.share
from {{ ref('hole_slots') }} as slots
inner join sides on slots.shot = sides.shot and slots.direction = sides.direction
where slots.landing = 'label'
