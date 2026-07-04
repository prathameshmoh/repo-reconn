from fastapi import APIRouter

from app.schemas.search import Domain, DomainInfo
from app.services.github_service import DOMAIN_TOPIC_MAP

router = APIRouter(prefix="/api/domains", tags=["domains"])

DOMAIN_LABELS = {
    Domain.AI: "AI",
    Domain.MACHINE_LEARNING: "Machine Learning",
    Domain.WEB_DEVELOPMENT: "Web Development",
    Domain.MOBILE_DEVELOPMENT: "Mobile Development",
    Domain.CYBERSECURITY: "Cybersecurity",
    Domain.DATA_ENGINEERING: "Data Engineering",
    Domain.DEVOPS_CLOUD: "DevOps & Cloud",
    Domain.GAME_DEVELOPMENT: "Game Development",
    Domain.BLOCKCHAIN: "Blockchain",
    Domain.EMBEDDED_IOT: "Embedded & IoT",
}


@router.get("", response_model=list[DomainInfo])
async def list_domains() -> list[DomainInfo]:
    return [
        DomainInfo(id=d, label=DOMAIN_LABELS[d], topic_qualifiers=DOMAIN_TOPIC_MAP.get(d, []))
        for d in Domain
    ]
