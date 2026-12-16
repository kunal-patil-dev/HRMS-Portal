from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from hrms.models import (
    ConsultancyCase,
    ConsultancyClient,
    ConsultancyService,
    Department,
    Employee,
)


class Command(BaseCommand):
    help = "Create clearly labelled fictional HRMS sample data."

    def handle(self, *args, **options):
        today = timezone.localdate()
        departments = {}
        for name, description in [
            ("Valuation", "Property and asset valuation engagements."),
            ("Civil Engineering", "Plans, estimates and engineering certifications."),
            ("Client Advisory", "Client intake and real-estate advisory."),
            ("Operations", "Scheduling and document coordination."),
        ]:
            departments[name], _ = Department.objects.get_or_create(
                name=name,
                defaults={"description": description},
            )

        service_rows = [
            (
                "Property Valuation",
                "Market value assessment for sale, purchase and investment decisions across residential, commercial, industrial and agricultural properties in Maharashtra.",
            ),
            (
                "Bank & Loan Valuation",
                "Valuation reports for housing, mortgage and project finance lending workflows.",
            ),
            (
                "Building Plans & Estimates",
                "Preparation of sanctioned drawings, area statements and cost estimates for new and existing structures.",
            ),
            (
                "Consultancy Before Purchase",
                "Pre-purchase legal document review, market value assessment and over-valuation risk advice.",
            ),
            (
                "Industrial & Machinery Valuation",
                "Industrial asset valuation for MSMEs, DIC and subsidy documentation workflows.",
            ),
            (
                "Engineering Certification",
                "Structural stability, completion and technical verification reports.",
            ),
            (
                "Real-Estate Advisory",
                "Property due diligence and real-estate decision support.",
            ),
        ]
        services = {}
        service_count = 0
        for name, description in service_rows:
            services[name], created = ConsultancyService.objects.get_or_create(
                name=name,
                defaults={"description": description, "default_fee": Decimal("0.00")},
            )
            service_count += int(created)

        employee_rows = [
            ("DEMO-001", "Aarav", "Kulkarni", "demo.employee001@example.com", "Valuer", "Valuation", "42000.00"),
            ("DEMO-002", "Meera", "Joshi", "demo.employee002@example.com", "Civil Engineer", "Civil Engineering", "48000.00"),
            ("DEMO-003", "Nikhil", "Pawar", "demo.employee003@example.com", "Asset Valuation Analyst", "Valuation", "39000.00"),
            ("DEMO-004", "Sneha", "Patil", "demo.employee004@example.com", "Plans & Estimates Engineer", "Civil Engineering", "46000.00"),
            ("DEMO-005", "Omkar", "Deshmukh", "demo.employee005@example.com", "Client Advisory Associate", "Client Advisory", "36000.00"),
            ("DEMO-006", "Riya", "Shaikh", "demo.employee006@example.com", "Operations Coordinator", "Operations", "34000.00"),
        ]
        employees = {}
        employee_count = 0
        for index, row in enumerate(employee_rows):
            employee_id, first_name, last_name, email, designation, department, salary = row
            employees[employee_id], created = Employee.objects.get_or_create(
                employee_id=employee_id,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "designation": designation,
                    "department": departments[department],
                    "date_of_joining": today - timedelta(days=180 - index * 14),
                    "basic_salary": Decimal(salary),
                    "address": "DEMO profile - Pune, Maharashtra",
                    "is_demo": True,
                },
            )
            employee_count += int(created)

        client_rows = [
            ("DEMO - Pune Home Buyer", "Individual", "Demo Contact One", "demo.client1@example.com", "Pune"),
            ("DEMO - Sahyadri Finance Sample", "Financial Institution", "Demo Contact Two", "demo.client2@example.com", "Pune"),
            ("DEMO - Aster Buildworks", "Builder", "Demo Contact Three", "demo.client3@example.com", "Nashik"),
            ("DEMO - Vidarbha Manufacturing Sample", "Company", "Demo Contact Four", "demo.client4@example.com", "Nagpur"),
        ]
        clients = {}
        client_count = 0
        for name, client_type, contact_person, email, district in client_rows:
            clients[name], created = ConsultancyClient.objects.get_or_create(
                name=name,
                defaults={
                    "client_type": client_type,
                    "contact_person": contact_person,
                    "email": email,
                    "address": f"DEMO address - {district}, Maharashtra",
                    "is_demo": True,
                },
            )
            client_count += int(created)

        case_rows = [
            (
                "DEMO - Residential market valuation",
                "DEMO - Pune Home Buyer",
                "Property Valuation",
                "DEMO-001",
                "Residential",
                "Pune",
                "Site visit",
                7,
            ),
            (
                "DEMO - Housing finance valuation",
                "DEMO - Sahyadri Finance Sample",
                "Bank & Loan Valuation",
                "DEMO-003",
                "Commercial",
                "Pune",
                "In progress",
                12,
            ),
            (
                "DEMO - Building plan and estimate",
                "DEMO - Aster Buildworks",
                "Building Plans & Estimates",
                "DEMO-004",
                "Building project",
                "Nashik",
                "Awaiting documents",
                18,
            ),
            (
                "DEMO - Machinery asset valuation",
                "DEMO - Vidarbha Manufacturing Sample",
                "Industrial & Machinery Valuation",
                "DEMO-003",
                "Machinery",
                "Nagpur",
                "New",
                14,
            ),
            (
                "DEMO - Pre-purchase property review",
                "DEMO - Pune Home Buyer",
                "Consultancy Before Purchase",
                "DEMO-005",
                "Residential",
                "Pune",
                "Draft report",
                5,
            ),
            (
                "DEMO - Structural stability inspection",
                "DEMO - Aster Buildworks",
                "Engineering Certification",
                "DEMO-002",
                "Building project",
                "Nashik",
                "Completed",
                -2,
            ),
        ]
        case_count = 0
        for title, client, service, employee, asset_type, district, status, due_days in case_rows:
            _, created = ConsultancyCase.objects.get_or_create(
                title=title,
                client=clients[client],
                defaults={
                    "service": services[service],
                    "asset_type": asset_type,
                    "property_address": f"DEMO site - {district}, Maharashtra",
                    "district": district,
                    "assigned_to": employees[employee],
                    "received_on": today - timedelta(days=2),
                    "due_date": today + timedelta(days=due_days),
                    "status": status,
                    "quoted_fee": Decimal("0.00"),
                    "payment_status": "Not invoiced",
                    "notes": "Fictional sample record for software demonstration. Replace with verified engagement data.",
                    "is_demo": True,
                },
            )
            case_count += int(created)

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready: "
            f"{employee_count} employees, {client_count} clients, "
            f"{service_count} services, {case_count} cases added."
        ))
        self.stdout.write("Run this command again safely; existing sample records are preserved.")
