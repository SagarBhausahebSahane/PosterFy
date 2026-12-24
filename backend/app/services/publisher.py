"""Platform publisher dispatch. Providers are deliberately fail-closed until OAuth is configured."""
from . import youtube, linkedin, instagram, facebook, threads

SERVICES = {"youtube": youtube, "linkedin": linkedin, "instagram": instagram, "facebook": facebook, "threads": threads}

async def publish(platform: str, account: dict, content: dict) -> dict:
    return await SERVICES[platform].publish(account, content)
