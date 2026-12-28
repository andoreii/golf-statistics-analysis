create schema golf;

create table golf.course (
  course_id  integer generated always as identity primary key,
  name       text not null,
  city       text not null,
  region     text not null,            -- state or province
  country    text not null,
  unique (name, city, region, country)
);

create table golf.course_hole (
  course_id    integer  not null references golf.course,
  hole_number  smallint not null check (hole_number between 1 and 18),
  par          smallint not null check (par between 3 and 6),
  hcp_index    smallint not null check (hcp_index between 1 and 18),
  primary key (course_id, hole_number),
  unique (course_id, hcp_index)
);

create table golf.tee (
  tee_id         integer generated always as identity primary key,
  course_id      integer      not null references golf.course,
  name           text         not null,
  course_rating  numeric(4,1) not null check (course_rating between 25 and 90),
  slope_rating   smallint     not null check (slope_rating between 55 and 155),
  unique (course_id, name)
);

create table golf.tee_hole (
  tee_id       integer  not null references golf.tee,
  hole_number  smallint not null check (hole_number between 1 and 18),
  yardage      smallint not null check (yardage between 40 and 800),
  primary key (tee_id, hole_number)
);

create table golf.club (
  club_code   text primary key,        -- driver, 3w, 7i, pw, 56
  name        text not null unique,
  club_type   text not null
              check (club_type in ('driver','wood','hybrid','iron','wedge','putter')),
  sort_order  smallint not null unique -- longest to shortest, for charts
);

create table golf.shot_result (
  result_code  text primary key,
  direction    text not null
               check (direction in ('on_target','left','right','long','short')),
  landed       text not null
               check (landed in ('fairway','green','rough_or_other','bunker',
                                 'water','out_of_bounds','lost','out_unknown')),
  is_playable  boolean not null generated always as
               (landed in ('fairway','green','rough_or_other','bunker')) stored
);

insert into golf.shot_result (result_code, direction, landed)
values ('fairway', 'on_target', 'fairway'),
       ('green',   'on_target', 'green');

-- 4 directions x 6 landing spots: right, bunker_right, out_right, water_right ...
insert into golf.shot_result (result_code, direction, landed)
select l.prefix || d.direction, d.direction, l.landed
from (values ('left'), ('right'), ('long'), ('short')) as d(direction)
cross join (values ('',        'rough_or_other'),
                   ('bunker_', 'bunker'),
                   ('out_',    'out_unknown'),
                   ('water_',  'water'),
                   ('ob_',     'out_of_bounds'),
                   ('lost_',   'lost')) as l(prefix, landed);

create table golf.round (
  round_id          uuid primary key default gen_random_uuid(),
  source_key        text unique,       -- lets a CSV be reloaded without duplicates
  played_on         date    not null,
  tee_id            integer not null references golf.tee,
  segment           text    not null check (segment in ('full','front','back')),
  tracking_level    text    not null check (tracking_level in ('strokes','putts','full')),
  weather           text,
  temperature_f     smallint check (temperature_f between -20 and 130),
  wind_mph          smallint check (wind_mph between 0 and 100),
  course_condition  text
);

create table golf.hole_score (
  round_id                uuid     not null references golf.round on delete cascade,
  hole_number             smallint not null check (hole_number between 1 and 18),
  strokes                 smallint not null check (strokes between 1 and 25),
  putts                   smallint check (putts >= 0),
  first_putt_distance_ft  smallint check (first_putt_distance_ft between 0 and 200),
  penalties               smallint check (penalties >= 0),
  tee_result              text references golf.shot_result,
  tee_club                text references golf.club,
  approach_distance_yds   smallint check (approach_distance_yds between 1 and 700),
  approach_result         text references golf.shot_result
                          check (approach_result <> 'fairway'),
  approach_club           text references golf.club,
  primary key (round_id, hole_number),
  -- the tee shot is neither a putt nor a penalty
  check (coalesce(putts, 0) + coalesce(penalties, 0) < strokes),
  check (first_putt_distance_ft is null or coalesce(putts, 0) > 0)
);

-- Rules that need the hole's par or the nine played, so a CHECK can't express them.
create function golf.check_hole_score() returns trigger
language plpgsql set search_path = '' as $$
declare
  v_segment text;
  v_par     smallint;
begin
  select r.segment, h.par into v_segment, v_par
  from golf.round r
  join golf.tee t on t.tee_id = r.tee_id
  left join golf.course_hole h
    on h.course_id = t.course_id and h.hole_number = new.hole_number
  where r.round_id = new.round_id;

  if v_par is null then
    raise exception 'hole % does not exist on this course', new.hole_number;
  end if;
  if (v_segment = 'front' and new.hole_number > 9)
     or (v_segment = 'back' and new.hole_number < 10) then
    raise exception 'hole % is not on the % nine', new.hole_number, v_segment;
  end if;
  if v_par = 3 and new.tee_result = 'fairway' then
    raise exception 'hole % is a par 3 and has no fairway result', new.hole_number;
  end if;
  if v_par = 3 and num_nonnulls(new.approach_distance_yds,
                                new.approach_result, new.approach_club) > 0 then
    raise exception 'hole % is a par 3 and has no approach shot', new.hole_number;
  end if;
  return new;
end $$;

create trigger check_hole_score
before insert or update on golf.hole_score
for each row execute function golf.check_hole_score();

-- Supabase can expose tables over a public API. With no policies, this denies everyone.
alter table golf.course      enable row level security;
alter table golf.course_hole enable row level security;
alter table golf.tee         enable row level security;
alter table golf.tee_hole    enable row level security;
alter table golf.club        enable row level security;
alter table golf.shot_result enable row level security;
alter table golf.round       enable row level security;
alter table golf.hole_score  enable row level security;
