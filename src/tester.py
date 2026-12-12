import asyncio

from media_sources.fmteam import FMTeamSource
from media_sources.mangamoins import MangaMoinsSource
from media_sources.mangaplus import MangaPlusSource

fmteam = FMTeamSource()
mangamoins = MangaMoinsSource(["one_piece"])
mangaplus = MangaPlusSource([700014, 700006])


async def main():
    print("1. Testing FMTeam")
    await fmteam.test()

    print("2. Testing MangaMoins")
    await mangamoins.test()

    print("3. Testing MangaPlus")
    await mangaplus.test()


if __name__ == "__main__":
    asyncio.run(main())
