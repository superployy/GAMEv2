import asyncio
import discord
from discord.ext import commands
from bot.utils.embeds import challenge_embed, rps_result_embed, error_embed, success_embed
from bot.utils.game_logic import RPS_CHOICES, rps_determine_winner
from bot.utils.matchmaking import matchmaking, GameSession
from bot.database.db_utils import get_or_create_player, update_player_stats, log_game


class RPSChoiceView(discord.ui.View):
    """Secret choice buttons — only the target player sees them."""

    def __init__(self, player: discord.Member):
        super().__init__(timeout=30)
        self.player = player
        self.choice: str | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.player.id:
            await interaction.response.send_message("This isn't your game!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="🪨 Rock", style=discord.ButtonStyle.secondary)
    async def rock(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.choice = "rock"
        self.stop()
        await interaction.response.send_message("You chose 🪨 Rock! Waiting for the result…", ephemeral=True)

    @discord.ui.button(label="📄 Paper", style=discord.ButtonStyle.secondary)
    async def paper(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.choice = "paper"
        self.stop()
        await interaction.response.send_message("You chose 📄 Paper! Waiting for the result…", ephemeral=True)

    @discord.ui.button(label="✂️ Scissors", style=discord.ButtonStyle.secondary)
    async def scissors(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.choice = "scissors"
        self.stop()
        await interaction.response.send_message("You chose ✂️ Scissors! Waiting for the result…", ephemeral=True)


class ChallengeView(discord.ui.View):
    """Accept / Decline buttons sent to the challenged player."""

    def __init__(self, challenger: discord.Member, challenged: discord.Member):
        super().__init__(timeout=60)
        self.challenger = challenger
        self.challenged = challenged
        self.accepted: bool | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.challenged.id:
            await interaction.response.send_message("This challenge isn't for you!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="✅ Accept", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.accepted = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="❌ Decline", style=discord.ButtonStyle.danger)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.accepted = False
        self.stop()
        await interaction.response.defer()


class RockPaperScissors(commands.Cog, name="Rock Paper Scissors"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check_game_allowed(self, ctx: commands.Context) -> bool:
        from bot.database.db_utils import get_or_create_guild
        guild = await get_or_create_guild(ctx.guild.id)
        if not guild.rps_enabled:
            await ctx.send(embed=error_embed("Game Disabled", "Rock Paper Scissors is disabled on this server."))
            return False
        if guild.game_channel_id and ctx.channel.id != guild.game_channel_id:
            await ctx.send(
                embed=error_embed("Wrong Channel", f"Games must be played in <#{guild.game_channel_id}>."),
                delete_after=10,
            )
            return False
        return True

    @commands.command(name="rps")
    @commands.guild_only()
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def rps(self, ctx: commands.Context, opponent: discord.Member):
        """Challenge someone to Rock Paper Scissors. Usage: !rps @user"""
        if opponent.bot:
            return await ctx.send(embed=error_embed("Invalid Opponent", "You can't challenge a bot."))
        if opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Opponent", "You can't challenge yourself."))
        if not await self._check_game_allowed(ctx):
            return
        if matchmaking.is_in_game(ctx.author.id, ctx.guild.id):
            return await ctx.send(embed=error_embed("Already In Game", "Finish your current game first."))

        # Send challenge
        view = ChallengeView(ctx.author, opponent)
        msg = await ctx.send(
            content=opponent.mention,
            embed=challenge_embed(ctx.author, opponent, "Rock Paper Scissors"),
            view=view,
        )
        await view.wait()

        if not view.accepted:
            await msg.edit(
                embed=error_embed("Challenge Declined", f"{opponent.display_name} declined the challenge."),
                view=None,
            )
            return

        await msg.edit(
            embed=success_embed("Challenge Accepted!", "Both players, choose your move below!"),
            view=None,
        )

        # Both players pick simultaneously
        p1_view = RPSChoiceView(ctx.author)
        p2_view = RPSChoiceView(opponent)

        p1_msg = await ctx.send(f"{ctx.author.mention}, pick your move!", view=p1_view)
        p2_msg = await ctx.send(f"{opponent.mention}, pick your move!", view=p2_view)

        await asyncio.gather(p1_view.wait(), p2_view.wait())

        await p1_msg.delete()
        await p2_msg.delete()

        p1_choice = p1_view.choice or "rock"
        p2_choice = p2_view.choice or "rock"

        result = rps_determine_winner(p1_choice, p2_choice)

        if result == "p1":
            winner, loser = ctx.author, opponent
        elif result == "p2":
            winner, loser = opponent, ctx.author
        else:
            winner = loser = None

        await ctx.send(embed=rps_result_embed(winner, ctx.author, opponent, p1_choice, p2_choice))

        # Save stats
        await get_or_create_player(ctx.author.id, ctx.author.display_name)
        await get_or_create_player(opponent.id, opponent.display_name)

        if winner:
            await update_player_stats(winner.id, "win", "rps")
            await update_player_stats(loser.id, "loss", "rps")
            await log_game("rps", ctx.guild.id, winner.id, loser.id, "win")
        else:
            await update_player_stats(ctx.author.id, "draw", "rps")
            await update_player_stats(opponent.id, "draw", "rps")
            await log_game("rps", ctx.guild.id, None, None, "draw")


async def setup(bot: commands.Bot):
    await bot.add_cog(RockPaperScissors(bot))
