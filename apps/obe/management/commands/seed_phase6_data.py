"""
Management command to seed realistic Phase 6 Outcome-Based Education (OBE)
and NBA accreditation foundation data:
- Official 12-PO Framework (Washington Accord / VTU pre-2025)
- Official 11-PO Framework (VTU 2025 scheme onwards)
- PEOs and PSOs for B.E. Computer Science & Engineering
- Course Outcomes (COs) for active courses (22CS52 and 25CS101) with Bloom's levels
- CO-PO and CO-PSO Articulation Matrices with pedagogical justifications
- Versioned OBE Attainment Policies (80:20 Direct/Indirect split, 3-point rubric)
- Assessment Component CO Targets (linking Phase 5 assessments to COs)
- Calculated and Approved Course Attainment Runs with full PO matrices
- NBA Evidence Records for Criterion 3 with formal peer reviews
"""

from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from apps.institution.models import (
    Program, AcademicRegulationScheme, Cohort, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseOffering
from apps.assessment.models import AssessmentComponent
from apps.obe.models import (
    ProgramEducationalObjective, ProgramSpecificOutcome, ProgramOutcome,
    CourseOutcome, COPOMapping, OBEAttainmentPolicy, AssessmentCOTarget,
    CourseAttainmentRun, NBAEvidenceRecord, BloomTaxonomyLevel, MappingLevel, AttainmentRunStatus
)


class Command(BaseCommand):
    help = "Seed realistic Phase 6 OBE and NBA accreditation foundation data"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Phase 6 OBE & NBA Foundation data..."))

        admin_user = User.objects.filter(username='admin').first() or User.objects.first()
        prog_cse = Program.objects.filter(code__in=['CS', 'BE-CSE']).first() or Program.objects.first()
        scheme_2022 = AcademicRegulationScheme.objects.filter(scheme_year=2022).first()
        scheme_2025 = AcademicRegulationScheme.objects.filter(scheme_year=2025).first()

        # -------------------------------------------------------------
        # 1. Seed Official Program Outcomes (POs)
        # -------------------------------------------------------------
        self.stdout.write("  Seeding official Graduate Attributes & Program Outcomes...")

        # 12-PO Framework (Washington Accord / NBA standard for pre-2025 schemes)
        po_12_definitions = [
            (1, "Engineering Knowledge", "Apply the knowledge of mathematics, science, engineering fundamentals, and an engineering specialization to the solution of complex engineering problems."),
            (2, "Problem Analysis", "Identify, formulate, review research literature, and analyze complex engineering problems reaching substantiated conclusions using first principles of mathematics, natural sciences, and engineering sciences."),
            (3, "Design/Development of Solutions", "Design solutions for complex engineering problems and design system components or processes that meet the specified needs with appropriate consideration for the public health and safety, and the cultural, societal, and environmental considerations."),
            (4, "Conduct Investigations of Complex Problems", "Use research-based knowledge and research methods including design of experiments, analysis and interpretation of data, and synthesis of the information to provide valid conclusions."),
            (5, "Modern Tool Usage", "Create, select, and apply appropriate techniques, resources, and modern engineering and IT tools including prediction and modeling to complex engineering activities with an understanding of the limitations."),
            (6, "The Engineer and Society", "Apply reasoning informed by the contextual knowledge to assess societal, health, safety, legal and cultural issues and the consequent responsibilities relevant to the professional engineering practice."),
            (7, "Environment and Sustainability", "Understand the impact of the professional engineering solutions in societal and environmental contexts, and demonstrate the knowledge of, and need for sustainable development."),
            (8, "Ethics", "Apply ethical principles and commit to professional ethics and responsibilities and norms of the engineering practice."),
            (9, "Individual and Team Work", "Function effectively as an individual, and as a member or leader in diverse teams, and in multidisciplinary settings."),
            (10, "Communication", "Communicate effectively on complex engineering activities with the engineering community and with society at large, such as, being able to comprehend and write effective reports and design documentation, make effective presentations, and give and receive clear instructions."),
            (11, "Project Management and Finance", "Demonstrate knowledge and understanding of the engineering and management principles and apply these to one’s own work, as a member and leader in a team, to manage projects and in multidisciplinary environments."),
            (12, "Life-long Learning", "Recognize the need for, and have the preparation and ability to engage in independent and life-long learning in the broadest context of technological change."),
        ]

        for num, title, desc in po_12_definitions:
            ProgramOutcome.objects.get_or_create(
                framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
                code=f"PO{num}",
                defaults={
                    'number': num,
                    'title': title,
                    'description': desc,
                    'scheme': scheme_2022
                }
            )

        # 11-PO Framework (2025 scheme onwards: strictly 11 outcomes, NO PO12)
        po_11_definitions = [
            (1, "Engineering Knowledge", "Apply knowledge of mathematics, science, computing, and engineering fundamentals to solve complex technological challenges."),
            (2, "Problem Analysis", "Formulate, research, and evaluate complex computational and engineering problems using verified principles."),
            (3, "Design & Innovation of Solutions", "Architect sustainable, secure, and resilient system solutions addressing public welfare, societal, and environmental parameters."),
            (4, "Scientific & Engineering Investigations", "Design experiments, analyze complex multi-dimensional datasets, and derive substantiated technical conclusions."),
            (5, "Modern Tools & Digital Technologies", "Select and leverage state-of-the-art software tools, emulation frameworks, and AI-assisted engineering instruments responsibly."),
            (6, "Societal, Legal & Environmental Impact", "Evaluate societal, ethical, legal, and environmental consequences of technological implementations."),
            (7, "Professional Ethics & Digital Integrity", "Uphold highest standards of engineering ethics, data privacy, and intellectual property compliance."),
            (8, "Collaborative Teamwork & Inclusive Leadership", "Collaborate and lead effectively in diverse, multi-disciplinary, and cross-functional teams."),
            (9, "Technical & Professional Communication", "Articulate technical ideas with precision through technical documentation, system blueprints, and executive presentations."),
            (10, "Project Engineering & Resource Management", "Apply engineering economics, agile methodologies, and resource optimization to deliver sustainable projects."),
            (11, "Adaptive & Self-Directed Learning", "Demonstrate continuous curiosity and adaptive self-learning to master emerging technologies throughout professional life."),
        ]

        for num, title, desc in po_11_definitions:
            ProgramOutcome.objects.get_or_create(
                framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO,
                code=f"PO{num}",
                defaults={
                    'number': num,
                    'title': title,
                    'description': desc,
                    'scheme': scheme_2025
                }
            )

        self.stdout.write(self.style.SUCCESS("  12-PO and 11-PO frameworks verified and coexisting."))

        # -------------------------------------------------------------
        # 2. Seed PEOs & PSOs for Computer Science & Engineering
        # -------------------------------------------------------------
        if prog_cse:
            self.stdout.write(f"  Seeding PEOs and PSOs for {prog_cse.name}...")

            peos_data = [
                ("PEO1", "Professional Core Competence", "Graduates will excel in professional engineering careers, software industry leadership, and higher technical education.", 1),
                ("PEO2", "Technical Innovation & Research", "Graduates will analyze real-world challenges, architect innovative computational systems, and contribute to scientific advancement.", 2),
                ("PEO3", "Ethics & Continuous Learning", "Graduates will exhibit professional ethics, social responsibility, effective teamwork, and continuous self-learning.", 3),
            ]
            for code, title, desc, order in peos_data:
                ProgramEducationalObjective.objects.get_or_create(
                    program=prog_cse,
                    code=code,
                    defaults={'title': title, 'description': desc, 'order': order, 'is_active': True}
                )

            psos_data = [
                ("PSO1", "Software Architecture & Intelligent Systems", "Design and develop high-performance software systems leveraging modern algorithms, artificial intelligence, and data structures.", 1),
                ("PSO2", "Cloud Computing, Networking & Security", "Architect distributed cloud environments, computer networks, and enterprise cybersecurity mechanisms.", 2),
            ]
            for code, title, desc, order in psos_data:
                ProgramSpecificOutcome.objects.get_or_create(
                    program=prog_cse,
                    code=code,
                    defaults={'title': title, 'description': desc, 'order': order, 'is_active': True}
                )

        # -------------------------------------------------------------
        # 3. Seed Course Outcomes (COs)
        # -------------------------------------------------------------
        self.stdout.write("  Seeding Course Outcomes for benchmark courses...")

        # Course 1: 22CS52 - Computer Networks (2022 Scheme - 12-PO)
        course_cn = Course.objects.filter(code='22CS52').first()
        cos_cn = []
        if course_cn:
            cn_co_defs = [
                ("CO1", 1, "Explain network protocol architectures, layered models, and physical/data-link framing mechanisms.", BloomTaxonomyLevel.L2, Decimal('60.00'), Decimal('2.50')),
                ("CO2", 2, "Apply medium access control protocols, error detection, and routing algorithms to network topologies.", BloomTaxonomyLevel.L3, Decimal('60.00'), Decimal('2.50')),
                ("CO3", 3, "Analyze transport layer flow control, sliding window protocols, TCP congestion control, and UDP sockets.", BloomTaxonomyLevel.L4, Decimal('60.00'), Decimal('2.50')),
                ("CO4", 4, "Design subnetting schemes, CIDR routing architectures, and IP addressing plans for enterprise networks.", BloomTaxonomyLevel.L6, Decimal('60.00'), Decimal('2.50')),
                ("CO5", 5, "Evaluate application layer protocols (DNS, HTTP, SMTP) and network security encryption mechanisms.", BloomTaxonomyLevel.L5, Decimal('60.00'), Decimal('2.50')),
            ]
            for code, num, stmt, b_lvl, t_pct, t_lvl in cn_co_defs:
                co, _ = CourseOutcome.objects.get_or_create(
                    course=course_cn,
                    code=code,
                    defaults={
                        'number': num,
                        'statement': stmt,
                        'bloom_level': b_lvl,
                        'target_percentage': t_pct,
                        'target_level': t_lvl,
                        'is_active': True
                    }
                )
                cos_cn.append(co)

        # Course 2: 25CS101 - Problem Solving with Python (2025 Scheme - 11-PO)
        course_py = Course.objects.filter(code='25CS101').first()
        cos_py = []
        if course_py:
            py_co_defs = [
                ("CO1", 1, "Understand algorithmic problem-solving techniques and fundamental Python syntax constructs.", BloomTaxonomyLevel.L2, Decimal('60.00'), Decimal('2.50')),
                ("CO2", 2, "Apply modular programming, control flow structures, and Python data collections to numerical problems.", BloomTaxonomyLevel.L3, Decimal('60.00'), Decimal('2.50')),
                ("CO3", 3, "Analyze computational problem complexity and manipulate file structures and exception handlers.", BloomTaxonomyLevel.L4, Decimal('60.00'), Decimal('2.50')),
                ("CO4", 4, "Design object-oriented software components and data visualization pipelines for real-world scenarios.", BloomTaxonomyLevel.L6, Decimal('60.00'), Decimal('2.50')),
            ]
            for code, num, stmt, b_lvl, t_pct, t_lvl in py_co_defs:
                co, _ = CourseOutcome.objects.get_or_create(
                    course=course_py,
                    code=code,
                    defaults={
                        'number': num,
                        'statement': stmt,
                        'bloom_level': b_lvl,
                        'target_percentage': t_pct,
                        'target_level': t_lvl,
                        'is_active': True
                    }
                )
                cos_py.append(co)

        # -------------------------------------------------------------
        # 4. Seed CO-PO and CO-PSO Articulation Mappings
        # -------------------------------------------------------------
        self.stdout.write("  Configuring CO-PO and CO-PSO articulation matrices...")

        # 22CS52 (12-PO Scheme): Mappings
        if course_cn and cos_cn:
            pos_12_map = {po.number: po for po in ProgramOutcome.objects.filter(framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO)}
            psos_map = {pso.order: pso for pso in ProgramSpecificOutcome.objects.filter(program=prog_cse)}

            # Matrix: (CO_idx, PO_num, Level, Justification)
            cn_mappings = [
                # CO1
                (0, 1, 3, "Fundamental mathematical and physical networking principles are foundational."),
                (0, 2, 2, "Framing protocols require comparative analytical breakdown."),
                # CO2
                (1, 1, 3, "Algorithmic routing relies directly on graph theory and discrete mathematics."),
                (1, 2, 3, "Solving link state and distance vector convergence demands deep analysis."),
                (1, 3, 2, "Routing topology configuration involves protocol design parameters."),
                # CO3
                (2, 1, 2, "Transport mechanics embody specialized engineering principles."),
                (2, 2, 3, "Sliding window congestion analysis requires analytical modeling."),
                (2, 4, 2, "Packet trace investigation in Wireshark laboratory sessions."),
                # CO4
                (3, 1, 3, "Subnetting calculations apply binary arithmetic fundamentals."),
                (3, 2, 3, "Enterprise IP address allocation involves complex constraint analysis."),
                (3, 3, 3, "Architecting VLSM and CIDR addressing plans is a complete design task."),
                (3, 5, 2, "Emulating topologies using Cisco Packet Tracer and modern IT simulation tools."),
                # CO5: Notice PO12 mapping legitimately supported for 2022 Scheme!
                (4, 1, 2, "Application layer security mechanisms require specialized cryptography knowledge."),
                (4, 6, 2, "Security compliance and data privacy address legal and societal responsibilities."),
                (4, 8, 2, "Cryptographic integrity safeguards ethical computing norms."),
                (4, 12, 2, "Rapid evolution of networking paradigms requires lifelong independent learning."),
            ]
            for co_idx, po_num, lvl, just in cn_mappings:
                po_obj = pos_12_map.get(po_num)
                if po_obj and co_idx < len(cos_cn):
                    COPOMapping.objects.update_or_create(
                        course_outcome=cos_cn[co_idx],
                        program_outcome=po_obj,
                        defaults={'correlation_level': lvl, 'justification': just}
                    )

            # Map to PSO2 (Networking & Security)
            pso2 = psos_map.get(2)
            if pso2:
                for co in cos_cn:
                    COPOMapping.objects.update_or_create(
                        course_outcome=co,
                        program_specific_outcome=pso2,
                        defaults={'correlation_level': 3, 'justification': "Directly aligns with computer networks and infrastructure competencies."}
                    )

        # 25CS101 (11-PO Scheme): Mappings (Strictly NO PO12!)
        if course_py and cos_py:
            pos_11_map = {po.number: po for po in ProgramOutcome.objects.filter(framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO)}
            psos_map = {pso.order: pso for pso in ProgramSpecificOutcome.objects.filter(program=prog_cse)}

            py_mappings = [
                # CO1
                (0, 1, 3, "Algorithmic thinking applies foundational computational logic."),
                (0, 2, 2, "Control flow analysis involves problem decomposition."),
                # CO2
                (1, 1, 3, "Data structures apply discrete mathematical concepts."),
                (1, 2, 3, "Modular program design involves functional problem analysis."),
                (1, 3, 2, "Writing modular functions designs algorithmic software components."),
                # CO3
                (2, 1, 2, "Complexity analysis utilizes asymptotic notation fundamentals."),
                (2, 2, 3, "Performance bottleneck analysis requires methodical investigation."),
                (2, 4, 2, "Conducting runtime performance benchmark experiments."),
                # CO4
                (3, 1, 3, "Object-oriented design applies core software engineering principles."),
                (3, 2, 3, "System modeling demands architectural problem analysis."),
                (3, 3, 3, "Architecting OOP software pipelines is a synthesis and design activity."),
                (3, 5, 3, "Leveraging Python IDEs, Git version control, and data visualization libraries."),
            ]
            for co_idx, po_num, lvl, just in py_mappings:
                po_obj = pos_11_map.get(po_num)
                if po_obj and co_idx < len(cos_py):
                    COPOMapping.objects.update_or_create(
                        course_outcome=cos_py[co_idx],
                        program_outcome=po_obj,
                        defaults={'correlation_level': lvl, 'justification': just}
                    )

            # Map to PSO1 (Software Architecture & AI)
            pso1 = psos_map.get(1)
            if pso1:
                for co in cos_py:
                    COPOMapping.objects.update_or_create(
                        course_outcome=co,
                        program_specific_outcome=pso1,
                        defaults={'correlation_level': 3, 'justification': "Directly builds foundational software programming and data processing skills."}
                    )

        self.stdout.write(self.style.SUCCESS("  CO-PO and CO-PSO articulation matrices successfully populated."))

        # -------------------------------------------------------------
        # 5. Seed OBE Attainment Policies
        # -------------------------------------------------------------
        self.stdout.write("  Configuring OBE Attainment Policies...")

        pol_2022, _ = OBEAttainmentPolicy.objects.get_or_create(
            scheme=scheme_2022,
            version=1,
            defaults={
                'name': 'VTU 2022 Scheme OBE Attainment Policy (80:20 Direct/Indirect)',
                'direct_weight': Decimal('80.00'),
                'indirect_weight': Decimal('20.00'),
                'cie_direct_weight': Decimal('50.00'),
                'see_direct_weight': Decimal('50.00'),
                'level1_threshold_pct': Decimal('50.00'),
                'level2_threshold_pct': Decimal('60.00'),
                'level3_threshold_pct': Decimal('70.00'),
                'is_active': True,
            }
        )

        pol_2025, _ = OBEAttainmentPolicy.objects.get_or_create(
            scheme=scheme_2025,
            version=1,
            defaults={
                'name': 'VTU 2025 Scheme OBE Attainment Policy (80:20 Direct/Indirect)',
                'direct_weight': Decimal('80.00'),
                'indirect_weight': Decimal('20.00'),
                'cie_direct_weight': Decimal('50.00'),
                'see_direct_weight': Decimal('50.00'),
                'level1_threshold_pct': Decimal('50.00'),
                'level2_threshold_pct': Decimal('60.00'),
                'level3_threshold_pct': Decimal('70.00'),
                'is_active': True,
            }
        )

        # -------------------------------------------------------------
        # 6. Seed Assessment Component CO Targets & Attainment Runs
        # -------------------------------------------------------------
        self.stdout.write("  Connecting Phase 5 assessment components to CO targets...")

        offering_cn = CourseOffering.objects.filter(course=course_cn).first()
        if offering_cn and cos_cn:
            comps = offering_cn.assessment_components.all().order_by('id')
            if comps.count() >= 4:
                # IA-1 -> CO1, CO2
                AssessmentCOTarget.objects.get_or_create(assessment_component=comps[0], course_outcome=cos_cn[0], defaults={'max_marks_allocated': Decimal('15.00')})
                AssessmentCOTarget.objects.get_or_create(assessment_component=comps[0], course_outcome=cos_cn[1], defaults={'max_marks_allocated': Decimal('15.00')})
                # IA-2 -> CO3, CO4
                AssessmentCOTarget.objects.get_or_create(assessment_component=comps[1], course_outcome=cos_cn[2], defaults={'max_marks_allocated': Decimal('15.00')})
                AssessmentCOTarget.objects.get_or_create(assessment_component=comps[1], course_outcome=cos_cn[3], defaults={'max_marks_allocated': Decimal('15.00')})
                # IA-3 -> CO5
                AssessmentCOTarget.objects.get_or_create(assessment_component=comps[2], course_outcome=cos_cn[4], defaults={'max_marks_allocated': Decimal('30.00')})
                # AAT-1 -> CO1..CO5
                for co in cos_cn:
                    AssessmentCOTarget.objects.get_or_create(assessment_component=comps[3], course_outcome=co, defaults={'max_marks_allocated': Decimal('4.00')})

            # Execute and Approve Course Attainment Run
            self.stdout.write("  Executing Course Attainment Calculation Run for 22CS52...")
            run, _ = CourseAttainmentRun.objects.get_or_create(
                course_offering=offering_cn,
                version=1,
                defaults={
                    'policy': pol_2022,
                    'is_latest': True,
                    'status': AttainmentRunStatus.APPROVED,
                    'calculated_by': admin_user,
                    'approved_by': admin_user,
                    'approved_at': timezone.now(),
                    'review_comments': "Departmental evaluation committee verified direct assessments and student exit surveys. Target attainment achieved."
                }
            )
            # Run calculation
            run.calculate_attainment(indirect_survey_scores={
                'CO1': 2.70, 'CO2': 2.65, 'CO3': 2.50, 'CO4': 2.80, 'CO5': 2.60
            })
            run.status = AttainmentRunStatus.APPROVED
            run.approved_by = admin_user
            run.approved_at = timezone.now()
            run.save()

        # -------------------------------------------------------------
        # 7. Seed NBA Evidence Records (Criterion 3)
        # -------------------------------------------------------------
        self.stdout.write("  Creating NBA SAR Evidence Records for Criterion 3...")

        if prog_cse and scheme_2022 and offering_cn:
            NBAEvidenceRecord.objects.get_or_create(
                criterion_number="Criterion 3: Course Outcomes and Program Outcomes",
                sub_criterion="3.1.2 Record of Course Outcome Attainment",
                program=prog_cse,
                scheme=scheme_2022,
                course_offering=offering_cn,
                title="Verified Course File & Attainment Ledger for 22CS52 Computer Networks",
                defaults={
                    'description': "Complete academic course file containing CO statements, Bloom's levels, question paper mapped to COs, direct CIE assessment records, SEE performance ledgers, and PO attainment calculations.",
                    'document_url': "https://college-vault.internal.edu/obe/sar/criteria3/22CS52_course_file.pdf",
                    'owner': admin_user,
                    'reviewer': admin_user,
                    'status': 'APPROVED',
                    'review_remarks': "Verified against syllabus notifications and university circulars. Attainment calculations rigorously audited."
                }
            )

        self.stdout.write(self.style.SUCCESS("Phase 6 OBE & NBA Foundation seeding completed successfully!"))
