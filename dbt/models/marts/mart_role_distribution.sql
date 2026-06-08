-- mart_role_distribution: Role counts broken down by seniority

with enriched as (
    select * from {{ ref('int_job_enriched') }}
),

total_jobs as (
    select count(*) as total from enriched
),

role_seniority as (
    select
        role_label,
        seniority_level,
        count(*)                as job_count,
        avg(skill_count)        as avg_skill_count,
        avg(salary_kes_monthly) as avg_salary_kes
    from enriched
    group by role_label, seniority_level
),

role_totals as (
    select
        role_label,
        sum(job_count)          as role_total,
        avg(avg_salary_kes)     as role_avg_salary
    from role_seniority
    group by role_label
),

distribution as (
    select
        rs.role_label,
        rs.seniority_level,
        rs.job_count,
        rs.avg_skill_count,
        round(rs.avg_salary_kes, 0)         as avg_salary_kes,
        rt.role_total,
        tj.total                             as grand_total,
        round(
            100.0 * rs.job_count / nullif(tj.total, 0),
            2
        )                                    as pct_of_all_jobs,
        round(
            100.0 * rs.job_count / nullif(rt.role_total, 0),
            2
        )                                    as pct_within_role
    from role_seniority rs
    join role_totals rt on rt.role_label = rs.role_label
    cross join total_jobs tj
)

select * from distribution
order by role_total desc, seniority_level
