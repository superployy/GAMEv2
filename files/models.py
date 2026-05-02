from sqlalchemy import Column, Integer, String, DateTime, BigInteger, Boolean, func
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Player(Base):
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    discord_id = Column(BigInteger, unique=True, nullable=False, index=True)
    username = Column(String(100), nullable=False)
    wins = Column(Integer, default=0, nullable=False)
    losses = Column(Integer, default=0, nullable=False)
    draws = Column(Integer, default=0, nullable=False)
    rps_wins = Column(Integer, default=0, nullable=False)
    ttt_wins = Column(Integer, default=0, nullable=False)
    trivia_wins = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    @property
    def total_games(self) -> int:
        return self.wins + self.losses + self.draws

    @property
    def win_rate(self) -> float:
        if self.total_games == 0:
            return 0.0
        return round((self.wins / self.total_games) * 100, 1)


class GuildSettings(Base):
    __tablename__ = "guild_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    guild_id = Column(BigInteger, unique=True, nullable=False, index=True)
    prefix = Column(String(10), default="!", nullable=False)
    game_channel_id = Column(BigInteger, nullable=True)
    rps_enabled = Column(Boolean, default=True, nullable=False)
    ttt_enabled = Column(Boolean, default=True, nullable=False)
    trivia_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class GameHistory(Base):
    __tablename__ = "game_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_type = Column(String(30), nullable=False)
    guild_id = Column(BigInteger, nullable=False)
    winner_id = Column(BigInteger, nullable=True)
    loser_id = Column(BigInteger, nullable=True)
    result = Column(String(10), nullable=False)  # win / draw
    played_at = Column(DateTime(timezone=True), server_default=func.now())
