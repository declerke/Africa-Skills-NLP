-- mart_skill_demand: Skill mention counts and % of jobs requiring each skill

with job_skills as (
    select * from {{ ref('stg_job_skills') }}
),

total_jobs as (
    select count(distinct job_id) as total
    from {{ ref('stg_jobs') }}
),

skill_agg as (
    select
        skill_name,
        skill_category,
        count(distinct job_id)            as job_count,
        count(*)                          as mention_count
    from job_skills
    group by skill_name, skill_category
),

skill_demand as (
    select
        sa.skill_name,
        sa.skill_category,
        sa.job_count,
        sa.mention_count,
        tj.total                          as total_jobs,
        round(
            100.0 * sa.job_count / nullif(tj.total, 0),
            2
        )                                 as pct_jobs_requiring,
        rank() over (
            order by sa.job_count desc
        )                                 as demand_rank
    from skill_agg sa
    cross join total_jobs tj
)

select * from skill_demand
order by demand_rank
