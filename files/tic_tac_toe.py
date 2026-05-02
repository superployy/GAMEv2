import discord
from discord.ext import commands
from bot.utils.embeds import challenge_embed, ttt_board_embed, ttt_result_embed, error_embed, success_embed
from bot.utils.game_logic import make_board, make_move, check_winner, board_position_to_rc
from bot.utils.matchmaking import matchmaking, GameSession
from bot.database.db_utils import get_or_create_player, update_player_stats, log_game


class TTTButton(discord.ui.Button):
    def __init__(self, row: int, col: int):
        super().__init__(
            style=discord.ButtonStyle.secondary,
            label="\u200b",
            row=row,
        )
        self.ttt_row = row
        self.ttt_col = col

    async def callback(self, interaction: discord.Interaction):
        view: TTTView = self.view
        if interaction.user.id != view.current_player.id:
            await interaction.response.send_message("It's not your turn!", ephemeral=True)
            return

        symbol = "X" if view.current_player.id == view.p1.id else "O"
        if not make_move(view.board, self.ttt_row, self.ttt_col, symbol):
            await interaction.response.send_message("That cell is already taken!", ephemeral=True)
            return

        self.label = "❌" if symbol == "X" else "⭕"
        self.style = discord.ButtonStyle.danger if symbol == "X" else discord.ButtonStyle.primary
        self.disabled = True

        result = check_winner(view.board)
        if result:
            view.winner = view.current_player if result != "draw" else None
            view.stop()
            for child in view.children:
                child.disabled = True
            await interaction.response.edit_message(
                embed=ttt_result_embed(view.board, view.winner, view.p1, view.p2),
                view=view,
            )
        else:
            view.current_player = view.p2 if view.current_player.id == view.p1.id else view.p1
            await interaction.response.edit_message(
                embed=ttt_board_embed(view.board, view.current_player, view.p1, view.p2),
                view=view,
            )


class TTTView(discord.ui.View):
    def __init__(self, p1: discord.Member, p2: discord.Member):
        super().__init__(timeout=300)
        self.p1 = p1
        self.p2 = p2
        self.current_player = p1
        self.board = make_board()
        self.winner: discord.Member | None = None

        for r in range(3):
            for c in range(3):
                self.add_item(TTTButton(r, c))

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


class ChallengeView(discord.ui.View):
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


class TicTacToe(commands.Cog, name="Tic-Tac-Toe"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check_game_allowed(self, ctx: commands.Context) -> bool:
        from bot.database.db_utils import get_or_create_guild
        guild = await get_or_create_guild(ctx.guild.id)
        if not guild.ttt_enabled:
            await ctx.send(embed=error_embed("Game Disabled", "Tic-Tac-Toe is disabled on this server."))
            return False
        if guild.game_channel_id and ctx.channel.id != guild.game_channel_id:
            await ctx.send(
                embed=error_embed("Wrong Channel", f"Games must be played in <#{guild.game_channel_id}>."),
                delete_after=10,
            )
            return False
        return True

    @commands.command(name="ttt")
    @commands.guild_only()
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def ttt(self, ctx: commands.Context, opponent: discord.Member):
        """Challenge someone to Tic-Tac-Toe. Usage: !ttt @user"""
        if opponent.bot:
            return await ctx.send(embed=error_embed("Invalid Opponent", "You can't challenge a bot."))
        if opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Opponent", "You can't challenge yourself."))
        if not await self._check_game_allowed(ctx):
            return
        if matchmaking.is_in_game(ctx.author.id, ctx.guild.id):
            return await ctx.send(embed=error_embed("Already In Game", "Finish your current game first."))

        challenge_view = ChallengeView(ctx.author, opponent)
        msg = await ctx.send(
            content=opponent.mention,
            embed=challenge_embed(ctx.author, opponent, "Tic-Tac-Toe"),
            view=challenge_view,
        )
        await challenge_view.wait()

        if not challenge_view.accepted:
            await msg.edit(
                embed=error_embed("Challenge Declined", f"{opponent.display_name} declined the challenge."),
                view=None,
            )
            return

        game_view = TTTView(ctx.author, opponent)
        await msg.edit(
            embed=ttt_board_embed(game_view.board, game_view.current_player, ctx.author, opponent),
            view=game_view,
        )
        await game_view.wait()

        winner = game_view.winner
        loser = opponent if winner == ctx.author else ctx.author if winner else None

        await get_or_create_player(ctx.author.id, ctx.author.display_name)
        await get_or_create_player(opponent.id, opponent.display_name)

        if winner:
            await update_player_stats(winner.id, "win", "ttt")
            await update_player_stats(loser.id, "loss", "ttt")
            await log_game("ttt", ctx.guild.id, winner.id, loser.id, "win")
        else:
            await update_player_stats(ctx.author.id, "draw", "ttt")
            await update_player_stats(opponent.id, "draw", "ttt")
            await log_game("ttt", ctx.guild.id, None, None, "draw")


async def setup(bot: commands.Bot):
    await bot.add_cog(TicTacToe(bot))
